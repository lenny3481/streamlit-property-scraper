#!/usr/bin/env python3
"""
Streamlit Property Scraper App
Interactive web interface for scraping property sales data
"""

import streamlit as st
import requests
from bs4 import BeautifulSoup
import csv
import json
import time
import re
import os
from datetime import datetime
import pandas as pd
from io import StringIO, BytesIO
import zipfile


class StreamlitPropertyScraper:
    def __init__(self):
        self.base_url = "https://salesweb.civilview.com"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        })

        # County mapping
        self.counties = {
            "Atlantic County": "1",
            "Bergen County": "2",
            "Burlington County": "3",
            "Camden County": "4",
            "Cape May County": "5",
            "Cumberland County": "6",
            "Essex County": "7",
            "Gloucester County": "8",
            "Hudson County": "9",
            "Hunterdon County": "10",
            "Mercer County": "11",
            "Middlesex County": "12",
            "Monmouth County": "13",
            "Morris County": "14",
            "Ocean County": "15",
            "Passaic County": "16",
            "Salem County": "17",
            "Somerset County": "18",
            "Sussex County": "19",
            "Union County": "20",
            "Warren County": "21"
        }

        self.all_properties = []
        self.progress_callback = None

    def set_progress_callback(self, callback):
        """Set callback for progress updates"""
        self.progress_callback = callback

    def update_progress(self, message, progress=None):
        """Update progress in Streamlit"""
        if self.progress_callback:
            self.progress_callback(message, progress)

    def get_listing_page(self, county_id):
        """Fetch county listing page"""
        search_url = f"{self.base_url}/Sales/SalesSearch?countyId={county_id}"

        try:
            response = self.session.get(search_url, timeout=30)
            response.raise_for_status()
            return response.text
        except Exception as e:
            self.update_progress(f"❌ Error fetching listing page: {e}")
            return None

    def parse_listing_data(self, html_content, county_name):
        """Parse property listings from county page"""
        soup = BeautifulSoup(html_content, 'html.parser')
        properties = []

        tables = soup.find_all('table')

        for i, table in enumerate(tables):
            table_text = table.get_text()

            if any(keyword in table_text for keyword in ['Sheriff', 'Plaintiff', 'Defendant', 'Address', 'Foreclosure']):
                rows = table.find_all('tr')

                if len(rows) > 1:
                    header_row = rows[0]
                    headers = [th.get_text(strip=True) for th in header_row.find_all(['th', 'td'])]

                    for row in rows[1:]:
                        try:
                            cells = row.find_all(['td', 'th'])
                            if len(cells) >= 6:
                                sheriff_num = cells[1].get_text(strip=True) if len(cells) > 1 else ""
                                sales_date = cells[2].get_text(strip=True) if len(cells) > 2 else ""
                                plaintiff = cells[3].get_text(strip=True) if len(cells) > 3 else ""
                                defendant = cells[4].get_text(strip=True) if len(cells) > 4 else ""
                                address = cells[5].get_text(strip=True) if len(cells) > 5 else ""

                                property_id = None
                                details_link = None

                                link = cells[0].find('a')
                                if link:
                                    details_link = link.get('href', '')
                                    if 'PropertyId=' in details_link:
                                        property_id = details_link.split('PropertyId=')[1].split('&')[0]

                                property_data = {
                                    'county': county_name,
                                    'sheriff_number': sheriff_num,
                                    'sales_date': sales_date,
                                    'plaintiff': plaintiff,
                                    'defendant': defendant,
                                    'address': address,
                                    'property_id': property_id,
                                    'details_link': details_link,
                                    'status_history': json.dumps([]),
                                    'current_status': '',
                                    'current_status_date': ''
                                }

                                properties.append(property_data)

                        except Exception as e:
                            continue

        return properties

    def extract_status_history_json(self, soup):
        """Extract status history from detail page and return as JSON"""
        status_history = []
        page_text = soup.get_text()

        status_history_section = None
        headings = soup.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6'])
        for heading in headings:
            if 'status' in heading.get_text().lower() and 'history' in heading.get_text().lower():
                status_history_section = heading
                break

        if not status_history_section:
            tables = soup.find_all('table')
            for table in tables:
                table_text = table.get_text()
                if any(keyword in table_text.lower() for keyword in ['scheduled', 'adjourned', 'bankruptcy', 'expired', 'vacated']):
                    rows = table.find_all('tr')
                    for row in rows:
                        cells = row.find_all(['td', 'th'])
                        if len(cells) >= 2:
                            status_text = cells[0].get_text(strip=True)
                            date_text = cells[1].get_text(strip=True)

                            status_keywords = ['scheduled', 'adjourned', 'bankruptcy', 'expired', 'vacated', 'cancelled', 'postponed', 'writ']
                            if any(keyword in status_text.lower() for keyword in status_keywords):
                                status_text = re.sub(r'\s+', ' ', status_text.strip())
                                date_text = re.sub(r'\s+', ' ', date_text.strip())

                                if re.match(r'\d{1,2}/\d{1,2}/\d{4}', date_text):
                                    status_entry = {
                                        'status': status_text,
                                        'date': date_text
                                    }
                                    status_history.append(status_entry)

        if not status_history:
            status_patterns = [
                r'(Scheduled|Adjourned.*?|Bankruptcy|WRIT EXPIRED|SALE VACATED|CANCELLED|Postponed)[\s]*([0-9]{1,2}/[0-9]{1,2}/[0-9]{4})',
            ]

            for pattern in status_patterns:
                matches = re.findall(pattern, page_text, re.IGNORECASE)
                for match in matches:
                    if len(match) == 2:
                        status_text = match[0].strip()
                        date_text = match[1].strip()

                        status_entry = {
                            'status': status_text,
                            'date': date_text
                        }
                        status_history.append(status_entry)

        return status_history

    def extract_financial_data(self, soup):
        """Extract financial data like minimum bid, sale price, upset amount"""
        financial_data = {}
        page_text = soup.get_text()

        financial_patterns = [
            r'(?:Approx\.?\s*Upset|Upset|Minimum\s*Bid|Min\s*Bid)[\s:]*\$?([0-9,]+\.[0-9]{2})',
            r'(?:Approx\.?\s*Upset|Upset|Minimum\s*Bid|Min\s*Bid)[\s:]*\$([0-9,]+\.[0-9]{2})',
            r'(?:Sale\s*Price|Price|Amount)[\s:]*\$?([0-9,]+\.[0-9]{2})',
            r'(?:Sale\s*Price|Price|Amount)[\s:]*\$([0-9,]+\.[0-9]{2})',
            r'\$([0-9,]+\.[0-9]{2})',
        ]

        for pattern in financial_patterns:
            matches = re.findall(pattern, page_text, re.IGNORECASE)
            if matches:
                for match in matches:
                    if match and float(match.replace(',', '')) > 100:
                        amount_str = match
                        if 'upset' in pattern.lower() or 'minimum' in pattern.lower():
                            field_name = 'approx_upset'
                        elif 'sale' in pattern.lower() or 'price' in pattern.lower():
                            field_name = 'sale_price'
                        else:
                            field_name = 'financial_amount'

                        financial_data[field_name] = f"${amount_str}"
                        break

        tables = soup.find_all('table')
        for table in tables:
            rows = table.find_all('tr')
            for row in rows:
                cells = row.find_all(['td', 'th'])
                if len(cells) >= 2:
                    label = cells[0].get_text(strip=True).lower()
                    value = cells[1].get_text(strip=True)

                    if any(keyword in label for keyword in ['upset', 'minimum bid', 'sale price', 'price', 'amount']):
                        dollar_match = re.search(r'\$?([0-9,]+\.[0-9]{2})', value)
                        if dollar_match:
                            amount = dollar_match.group(1)
                            if 'upset' in label or 'minimum' in label:
                                financial_data['approx_upset'] = f"${amount}"
                            elif 'sale' in label or 'price' in label:
                                financial_data['sale_price'] = f"${amount}"
                            else:
                                financial_data['financial_amount'] = f"${amount}"

        return financial_data

    def extract_additional_financial_patterns(self, page_text, details):
        """Extract additional financial patterns from page text"""
        dollar_patterns = [
            r'(?:upset|bid|price|amount|cost|value)[\s:]*\$?([0-9,]+\.[0-9]{2})',
            r'\$([0-9,]+\.[0-9]{2})(?:\s*(?:upset|bid|price|amount|cost|value))',
        ]

        for pattern in dollar_patterns:
            matches = re.findall(pattern, page_text, re.IGNORECASE)
            if matches:
                for match in matches:
                    if match and float(match.replace(',', '')) > 100:
                        if 'approx_upset' not in details and 'sale_price' not in details:
                            details['financial_amount'] = f"${match}"
                        break

    def get_property_details(self, property_id):
        """Fetch detailed information for a specific property"""
        if not property_id:
            return {}

        details_url = f"{self.base_url}/Sales/SaleDetails?PropertyId={property_id}"

        try:
            response = self.session.get(details_url, timeout=30)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'html.parser')
            details = {}

            status_history = self.extract_status_history_json(soup)

            if status_history:
                seen = set()
                unique_history = []
                for entry in status_history:
                    key = f"{entry['status']} - {entry['date']}"
                    if key not in seen:
                        seen.add(key)
                        unique_history.append(entry)

                details['status_history'] = json.dumps(unique_history)
                most_recent = unique_history[-1]
                details['current_status'] = most_recent['status']
                details['current_status_date'] = most_recent['date']
            else:
                details['status_history'] = json.dumps([])
                details['current_status'] = 'Active'
                details['current_status_date'] = ''

            financial_data = self.extract_financial_data(soup)
            details.update(financial_data)

            dt_elements = soup.find_all('dt')
            for dt in dt_elements:
                label = dt.get_text(strip=True).rstrip(':')
                dd = dt.find_next_sibling('dd')
                if dd:
                    value = dd.get_text(strip=True)
                    if label and value:
                        details[label.lower().replace(' ', '_')] = value

            tables = soup.find_all('table')
            for table in tables:
                rows = table.find_all('tr')
                for row in rows:
                    cells = row.find_all(['td', 'th'])
                    if len(cells) >= 2:
                        label = cells[0].get_text(strip=True).rstrip(':')
                        value = cells[1].get_text(strip=True)
                        if label and value and len(label) < 50 and len(value) < 200:
                            details[label.lower().replace(' ', '_')] = value

            page_text = soup.get_text()
            self.extract_additional_financial_patterns(page_text, details)

            return details

        except Exception as e:
            return {
                'status_history': json.dumps([]),
                'current_status': 'Active',
                'current_status_date': ''
            }

    def scrape_county(self, county_name, county_id, max_properties=None):
        """Scrape properties for a specific county"""
        self.update_progress(f"🏛️ Starting {county_name} scraping...")

        html_content = self.get_listing_page(county_id)
        if not html_content:
            return []

        properties = self.parse_listing_data(html_content, county_name)

        if not properties:
            self.update_progress(f"❌ No properties found in {county_name}")
            return []

        if max_properties:
            properties = properties[:max_properties]
            self.update_progress(f"📊 Limited to {len(properties)} properties")

        county_properties = []
        total_properties = len(properties)

        for i, prop in enumerate(properties, 1):
            self.update_progress(
                f"🏠 Processing {county_name}: {i}/{total_properties} - {prop['sheriff_number']}",
                i / total_properties
            )

            details = self.get_property_details(prop['property_id'])
            full_property_data = {**prop, **details}
            county_properties.append(full_property_data)

            time.sleep(0.3)  # Reduced delay for faster processing

        self.update_progress(f"✅ Completed {county_name}: {len(county_properties)} properties")
        return county_properties

    def scrape_all_counties(self, max_properties_per_county=None):
        """Scrape all available counties"""
        all_results = []
        total_counties = len(self.counties)

        for i, (county_name, county_id) in enumerate(self.counties.items(), 1):
            self.update_progress(
                f"🌎 Starting county {i}/{total_counties}: {county_name}",
                i / total_counties
            )

            county_properties = self.scrape_county(county_name, county_id, max_properties_per_county)
            all_results.extend(county_properties)

            # Small delay between counties
            time.sleep(1)

        self.update_progress(f"🎉 All counties completed! Total properties: {len(all_results)}")
        return all_results


def main():
    st.set_page_config(
        page_title="Property Sales Scraper",
        page_icon="🏠",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    st.title("🏠 Property Sales Scraper")
    st.markdown("Scrape property sales data from New Jersey counties")

    # Initialize scraper
    if 'scraper' not in st.session_state:
        st.session_state.scraper = StreamlitPropertyScraper()
        st.session_state.scraping_data = []
        st.session_state.scraping_complete = False

    scraper = st.session_state.scraper

    # Sidebar
    st.sidebar.header("⚙️ Configuration")

    # County selection
    county_option = st.sidebar.radio(
        "Select Counties to Scrape:",
        ["Single County", "All Counties", "Custom Selection"]
    )

    selected_counties = []

    if county_option == "Single County":
        county_name = st.sidebar.selectbox(
            "Choose County:",
            options=list(scraper.counties.keys())
        )
        selected_counties = [county_name]

    elif county_option == "All Counties":
        selected_counties = list(scraper.counties.keys())
        st.sidebar.write(f"✅ All {len(selected_counties)} counties selected")

    elif county_option == "Custom Selection":
        selected_counties = st.sidebar.multiselect(
            "Select Counties:",
            options=list(scraper.counties.keys()),
            default=[]
        )

    # Max properties option
    max_properties = st.sidebar.number_input(
        "Max Properties per County (optional, 0 for all):",
        min_value=0,
        value=0,
        help="Set to 0 to scrape all properties"
    )

    # Progress placeholder
    progress_placeholder = st.empty()

    # Progress callback function
    def update_progress(message, progress=None):
        with progress_placeholder.container():
            if progress:
                st.progress(progress)
            st.info(message)

    scraper.set_progress_callback(update_progress)

    # Main content area
    col1, col2 = st.columns([2, 1])

    with col1:
        st.header("📊 Scraping Results")

        # Results placeholder
        results_placeholder = st.empty()

    with col2:
        st.header("🎯 Actions")

        # Scrape button
        if st.button("🚀 Start Scraping", type="primary", use_container_width=True):
            if not selected_counties:
                st.error("❌ Please select at least one county")
                return

            st.session_state.scraping_data = []
            st.session_state.scraping_complete = False

            try:
                if len(selected_counties) == 1:
                    # Single county scraping
                    county_name = selected_counties[0]
                    county_id = scraper.counties[county_name]
                    max_prop = max_properties if max_properties > 0 else None

                    results = scraper.scrape_county(county_name, county_id, max_prop)
                    st.session_state.scraping_data = results
                    st.session_state.scraping_complete = True

                else:
                    # Multiple counties
                    max_prop = max_properties if max_properties > 0 else None
                    all_results = []

                    total_counties = len(selected_counties)

                    for i, county_name in enumerate(selected_counties, 1):
                        update_progress(f"🌎 Processing county {i}/{total_counties}: {county_name}", i / total_counties)

                        county_id = scraper.counties[county_name]
                        county_properties = scraper.scrape_county(county_name, county_id, max_prop)
                        all_results.extend(county_properties)

                        time.sleep(1)  # Delay between counties

                    st.session_state.scraping_data = all_results
                    st.session_state.scraping_complete = True

            except Exception as e:
                st.error(f"❌ Scraping failed: {str(e)}")
                st.session_state.scraping_complete = False

    # Display results
    if st.session_state.scraping_complete and st.session_state.scraping_data:
        data = st.session_state.scraping_data

        with results_placeholder.container():
            st.success(f"✅ Scraping completed! {len(data)} properties found")

            # Summary stats
            col_a, col_b, col_c = st.columns(3)
            with col_a:
                st.metric("Total Properties", len(data))
            with col_b:
                # Count unique counties
                counties = len(set([prop.get('county', 'Unknown') for prop in data]))
                st.metric("Counties", counties)
            with col_c:
                # Count properties with financial data
                with_financial = len([prop for prop in data if any(prop.get(key) for key in ['sale_price', 'approx_upset', 'financial_amount'])])
                st.metric("With Financial Data", with_financial)

            # Data preview
            st.subheader("📋 Data Preview")

            # Convert to DataFrame for display
            df = pd.DataFrame(data)

            # Select columns to display
            display_columns = ['county', 'sheriff_number', 'address', 'plaintiff', 'defendant', 'current_status', 'sales_date']
            available_columns = [col for col in display_columns if col in df.columns]

            if available_columns:
                st.dataframe(df[available_columns].head(10), use_container_width=True)
            else:
                st.dataframe(df.head(10), use_container_width=True)

            # Download options
            st.subheader("💾 Download Options")

            # Create CSV
            csv_buffer = StringIO()
            if df.empty:
                st.warning("No data to download")
            else:
                df.to_csv(csv_buffer, index=False)
                csv_data = csv_buffer.getvalue()

                # CSV Download
                st.download_button(
                    label="📄 Download CSV",
                    data=csv_data,
                    file_name=f"property_sales_{datetime.now().strftime('%Y-%m-%d')}.csv",
                    mime="text/csv",
                    use_container_width=True
                )

                # Create Excel file
                excel_buffer = BytesIO()
                with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
                    df.to_excel(writer, index=False, sheet_name='Properties')

                excel_data = excel_buffer.getvalue()

                # Excel Download
                st.download_button(
                    label="📊 Download Excel",
                    data=excel_data,
                    file_name=f"property_sales_{datetime.now().strftime('%Y-%m-%d')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )

    elif not st.session_state.scraping_complete:
        with results_placeholder.container():
            st.info("👈 Select counties and click 'Start Scraping' to begin")

            # Instructions
            st.markdown("""
            ### 📖 How to Use:
            1. **Select Counties** in the sidebar
            2. **Set limits** (optional) for properties per county
            3. **Click 'Start Scraping'** to begin
            4. **Download results** as CSV or Excel

            ### 🏛️ Available Data:
            - Property details (address, plaintiff, defendant)
            - Status history in JSON format
            - Financial data (minimum bid, sale price)
            - Sheriff numbers and sales dates
            """)


if __name__ == "__main__":
    main()
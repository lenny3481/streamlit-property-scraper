# 🏠 Property Sales Scraper - Streamlit Web App

## 🚀 Quick Start

### Running Locally
```bash
# Install dependencies
pip install -r requirements_streamlit.txt

# Run the app
streamlit run streamlit_scraper.py
```

The app will open in your browser at `http://localhost:8501`

## 📱 Features

### 🏛️ County Selection Options
- **Single County**: Select and scrape one county at a time
- **All Counties**: Scrape all 21 New Jersey counties sequentially
- **Custom Selection**: Choose multiple specific counties

### ⚙️ Configuration
- **Max Properties**: Limit properties scraped per county (optional)
- **Progress Tracking**: Real-time progress updates during scraping
- **Rate Limiting**: Built-in delays to respect website limits

### 📊 Data Extraction
- **Property Details**: Address, plaintiff, defendant, sheriff number
- **Status History**: Complete timeline in JSON format
- **Financial Data**: Minimum bid, sale price, upset amounts
- **Court Information**: Sales dates, current status

### 💾 Export Options
- **CSV Download**: Standard CSV format with all fields
- **Excel Download**: Formatted Excel spreadsheet
- **Date-stamped Files**: Automatic file naming with current date

## 🌐 Deployment Options

### 1. Streamlit Cloud (Easiest)
1. Upload files to GitHub repository
2. Connect to Streamlit Cloud
3. App will be live at `your-app.streamlit.app`

### 2. Railway/Vercel
1. Install dependencies
2. Add startup command: `streamlit run streamlit_scraper.py --server.address=0.0.0.0 --server.port=$PORT`
3. Deploy using platform-specific instructions

### 3. Docker Deployment
```dockerfile
FROM python:3.9-slim

WORKDIR /app
COPY requirements_streamlit.txt .
RUN pip install -r requirements_streamlit.txt

COPY . .
EXPOSE 8501

CMD ["streamlit", "run", "streamlit_scraper.py", "--server.address=0.0.0.0"]
```

## 📋 Available Counties

The scraper covers all 21 New Jersey counties:
- Atlantic County
- Bergen County
- Burlington County
- Camden County
- Cape May County
- Cumberland County
- Essex County
- Gloucester County
- Hudson County
- Hunterdon County
- Mercer County
- Middlesex County
- Monmouth County
- Morris County
- Ocean County
- Passaic County
- Salem County
- Somerset County
- Sussex County
- Union County
- Warren County

## 🔧 Technical Details

### Data Fields Collected
- County name
- Sheriff number
- Sales date
- Plaintiff and Defendant
- Property address
- Current status and status history (JSON)
- Financial data (minimum bid, sale price)
- Property ID and detail links

### Performance Considerations
- **Rate Limiting**: 0.3s delay between property requests
- **Timeout**: 30s timeout for HTTP requests
- **Error Handling**: Graceful handling of network errors
- **Progress Updates**: Real-time feedback for long operations

### Browser Headers
The scraper uses realistic browser headers to avoid detection:
```python
{
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.5',
    'Accept-Encoding': 'gzip, deflate',
    'Connection': 'keep-alive',
    'Upgrade-Insecure-Requests': '1'
}
```

## 🚨 Important Notes

1. **Respectful Scraping**: Built-in delays prevent overwhelming the server
2. **Data Accuracy**: Financial data extraction may vary by county
3. **Legal Compliance**: Use responsibly and in accordance with website terms
4. **Session Management**: Uses persistent sessions for efficiency

## 📞 Support

For issues or questions:
1. Check the console output for error messages
2. Verify internet connectivity
3. Ensure all dependencies are installed
4. Test with smaller batches first
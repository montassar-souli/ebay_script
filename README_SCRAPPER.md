# eBay Data Scraper using BrightData

This script scrapes eBay data for gaming peripherals and storage devices using the BrightData API.

## Products being scraped:

- Gaming Mouse
- Gaming Keyboard
- Gaming Headset
- External Hard Drive (SSD)

## Setup Instructions

### 1. Install Python

Make sure Python 3.7 or higher is installed on your system.

### 2. Install Dependencies

Open a terminal/command prompt in this folder and run:

```bash
pip install -r requirements.txt
```

Or install the requests library directly:

```bash
pip install requests
```

### 3. Run the Scraper

Execute the script:

```bash
python scraper.py
```

## Usage

### Start a new scraping job

```bash
python scraper.py
```

This will:

1. Submit the scraping request to BrightData API
2. Receive a snapshot ID
3. Ask if you want to monitor progress and auto-download (recommended)

### Check snapshot status

```bash
python scraper.py check <snapshot_id>
```

Example: `python scraper.py check sd_mmb347vhojnu7fsdq`

### Download completed snapshot

```bash
python scraper.py download <snapshot_id>
```

### Monitor and auto-download

```bash
python scraper.py monitor <snapshot_id>
```

This checks the snapshot status every 30 seconds and automatically downloads when ready.

## How it works

1. **Submit Job**: Sends a POST request to BrightData API with 4 eBay URLs
2. **Get Snapshot ID**: API returns a snapshot ID (the job is now processing)
3. **Monitor Progress**: Script checks status periodically
4. **Download Data**: Once ready, downloads the scraped data as JSON

## Output Files

- `snapshot_id.txt` - Stores the latest snapshot ID
- `ebay_data_YYYYMMDD_HHMMSS.json` - Downloaded eBay data with timestamp

## Understanding Status Codes

- **202**: Request accepted, scraping in progress (normal!)
- **200**: Data is ready
- Status can be: `processing`, `ready`, `failed`

## Notes

- Make sure your BrightData API token is valid
- Scraping can take several minutes depending on data volume
- The script waits up to 10 minutes by default (configurable)
- All scraped data shows only sold and completed listings
- You can safely stop monitoring and resume later using the snapshot ID

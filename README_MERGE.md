# eBay Gaming & Storage Products Dataset

## 📊 Dataset Overview

This dataset contains **35,429 product listings** scraped from eBay, covering four popular product categories in the gaming and computer hardware market. The data was collected in March 2026 and includes recently sold items with pricing, condition, rating, and seller feedback information.

---

## 📁 Dataset Files

- **ebay_merged_data.csv** - Combined dataset (35,429 rows)
  - ebay_gaming_mouse.csv (11,280 listings)
  - ebay_gaming_keyboard.csv (7,321 listings)
  - ebay_external_hard_drive.csv (16,549 listings)
  - ebay_gaming_headset.csv (279 listings)

---

## 📋 Column Descriptions

| Column                       | Type           | Description                                                                  |
| ---------------------------- | -------------- | ---------------------------------------------------------------------------- |
| `category`                   | String         | Product category: gaming_mouse, gaming_keyboard, gaming_headset, external_hd |
| `title`                      | String         | Product title/name as listed on eBay                                         |
| `price`                      | String         | Sale price in USD (format: $XX.XX)                                           |
| `condition`                  | String         | Item condition (Brand New, Pre-Owned, Open Box, etc.)                        |
| `sold_date`                  | String         | Date when the item was sold (cleaned format)                                 |
| `shipping`                   | String         | Shipping cost (format: +$XX.XX delivery)                                     |
| `rating`                     | Float/String   | Product rating (1.0-5.0 scale, or N/A)                                       |
| `reviews_count`              | Integer/String | Number of product reviews (or N/A)                                           |
| `seller_feedback_percentage` | Float          | Seller's positive feedback percentage                                        |
| `seller_feedback_rating`     | String         | Seller's feedback rating (e.g., positive, neutral)                           |
| `seller_feedback_count`      | Integer        | Total number of seller feedback/reviews                                      |
| `url`                        | String         | Direct link to the eBay listing                                              |

---

## 🎯 Potential Use Cases

- **Price Prediction Models**: Predict product prices based on condition, ratings, and product type
- **Market Analysis**: Analyze pricing trends across gaming peripherals and storage devices
- **Product Recommendation Systems**: Build recommendation engines using product ratings and reviews
- **Shipping Cost Analysis**: Study shipping costs across different product categories
- **Sentiment Analysis**: Analyze product titles and ratings to understand market preferences
- **Time Series Analysis**: Examine selling patterns and price fluctuations over time
- **Classification Models**: Classify products by condition or predict popularity based on features

---

## 🔍 Data Characteristics

- **Total Records**: 35,429
- **Time Period**: March 2026
- **Source**: eBay marketplace
- **Product Categories**: 4 categories
  - **external_hd**: 16,549 listings (External Hard Drives & SSDs)
  - **gaming_mouse**: 11,280 listings (Gaming Mice)
  - **gaming_keyboard**: 7,321 listings (Gaming Keyboards)
  - **gaming_headset**: 279 listings (Gaming Headsets)
- **Data Collection Method**: Web scraping
- **Missing Values**: Some products have N/A values for rating and reviews_count (newer listings)
- **Enhanced Features**: Seller feedback split into 3 columns for better analysis

---

## 🚀 Kaggle Upload Guide

### **Title Suggestion**

```
eBay Gaming & Storage Products - 35K+ Sold Listings (March 2026)
```

### **Subtitle/Tagline**

```
Real-world pricing data with category labels, seller feedback metrics, and product ratings
```

### **Description for Kaggle**

Copy and paste this into the Kaggle description field:

````
# About This Dataset

This dataset contains over 35,000 real eBay listings for popular gaming peripherals and external storage devices sold in March 2026. It provides comprehensive information about product pricing, condition, shipping costs, customer ratings, and seller feedback metrics.

## What's Inside?

The dataset includes four product categories:
- 💾 External Hard Drives & SSDs (16,549 listings) - **external_hd**
- 🖱️ Gaming Mice (11,280 listings) - **gaming_mouse**
- ⌨️ Gaming Keyboards (7,321 listings) - **gaming_keyboard**
- 🎧 Gaming Headsets (279 listings) - **gaming_headset**

Each listing contains:
- **Category label** for easy filtering and analysis
- Product title and pricing information
- Item condition (Brand New, Pre-Owned, Open Box)
- Cleaned sale dates and shipping costs
- Product ratings and review counts
- **Seller feedback metrics** (percentage, rating, count) - great for trust analysis
- Direct URLs to original listings

## Potential Applications

This dataset is ideal for:
- **Price prediction and forecasting models**
- **Market trend analysis** in the gaming peripheral industry
- **Consumer behavior studies**
- **Product recommendation systems**
- **Data science and machine learning practice**
- **E-commerce market research**

## Data Quality

- Real-world data from actual eBay transactions
- Includes both popular brands and generic products
- Category labels added for easy filtering and segmentation
- Seller feedback parsed into separate columns for analysis
- Cleaned date format (removed "Sold" prefix)
- Some entries have N/A values for ratings (new products without reviews)
- All prices in USD with shipping costs included separately

## Getting Started

```python
import pandas as pd

# Load the dataset
df = pd.read_csv('ebay_merged_data.csv')

# Basic exploration
print(df.shape)  # (35429, 12)
print(df.columns)
print(df.head())

# Check category distribution
print(df['category'].value_counts())

# Clean price column
df['price_clean'] = df['price'].str.replace('$', '').str.replace(',', '').astype(float)

# Filter by category
gaming_mice = df[df['category'] == 'gaming_mouse']
external_storage = df[df['category'] == 'external_hd']
````

## Acknowledgments

Data collected from eBay marketplace. This dataset is intended for educational and research purposes only.

```

### **Tags to Add on Kaggle**
```

gaming, e-commerce, price-prediction, market-analysis, web-scraping,
eBay, consumer-electronics, machine-learning, regression, pricing-data,
keyboards, mice, headsets, storage-devices, retail-analytics

````

### **Usability Rating Tips**
To get a high usability score on Kaggle:
- ✅ Include this README in your upload
- ✅ Add detailed column descriptions (done above)
- ✅ Provide code examples in the description
- ✅ Mention data quality and limitations
- ✅ Specify the license (e.g., CC BY-SA 4.0 or Database Contents License)

---

## 📊 Quick Data Cleaning Tips

```python
import pandas as pd

# Load data
df = pd.read_csv('ebay_merged_data.csv')

# Clean price column
df['price_numeric'] = df['price'].str.replace('$', '').str.replace(',', '').astype(float)

# Clean shipping column
df['shipping_numeric'] = df['shipping'].str.extract(r'(\d+\.\d+)')[0].astype(float)

# Handle missing ratings
df['rating'] = pd.to_numeric(df['rating'], errors='coerce')
df['reviews_count'] = pd.to_numeric(df['reviews_count'], errors='coerce')

# Clean seller feedback columns
df['seller_feedback_percentage'] = pd.to_numeric(df['seller_feedback_percentage'], errors='coerce')
df['seller_feedback_count'] = pd.to_numeric(df['seller_feedback_count'], errors='coerce')

# Category is already included as first column!
print(df.groupby('category')['price_numeric'].describe())
````

---

## 📝 License Recommendation

For Kaggle, consider using:

- **CC0: Public Domain** (most permissive, allows any use)
- **CC BY-SA 4.0** (requires attribution, share-alike)
- **Database Contents License (DbCL)** (for database contents)

Note: Check eBay's terms of service regarding data usage and republication.

---

## 🤝 Contact & Contributions

For questions or suggestions about this dataset, please use the Kaggle discussion forum.

---

**Happy Data Science! 🚀**

import csv
import glob
import re

def determine_category(filename):
    """Determine the category based on the filename."""
    filename_lower = filename.lower()
    if 'mouse' in filename_lower:
        return 'gaming_mouse'
    elif 'keyboard' in filename_lower:
        return 'gaming_keyboard'
    elif 'headset' in filename_lower:
        return 'gaming_headset'
    elif 'hd' in filename_lower or 'hard' in filename_lower or 'external' in filename_lower:
        return 'external_hd'
    else:
        return 'unknown'

def parse_seller_feedback(feedback_str):
    """Parse seller_feedback into percentage, rating, and count."""
    if not feedback_str or feedback_str.strip() == '':
        return '', '', ''
    
    # Pattern to match: 98.9% positive (752) or similar
    pattern = r'([\d.]+)%\s*(\w+)\s*\(([^\)]+)\)'
    match = re.search(pattern, feedback_str)
    
    if match:
        percentage = match.group(1)
        rating = match.group(2)
        count_str = match.group(3).strip()
        
        # Convert count (handle formats like "152.2k")
        if 'k' in count_str.lower():
            count_num = float(count_str.lower().replace('k', '')) * 1000
            count = str(int(count_num))
        else:
            count = count_str.replace(',', '')
        
        return percentage, rating, count
    
    return '', '', ''

def clean_sold_date(sold_date_str):
    """Remove 'Sold  ' prefix from sold_date."""
    if not sold_date_str:
        return sold_date_str
    
    # Remove "Sold  " or "Sold " from the beginning
    cleaned = re.sub(r'^Sold\s+', '', sold_date_str, flags=re.IGNORECASE)
    return cleaned.strip()

# Get all CSV files in the current directory (excluding the output file)
csv_files = [f for f in glob.glob('*.csv') if f != 'ebay_merged_data.csv']

print(f"Found {len(csv_files)} CSV files to merge:")
for file in csv_files:
    print(f"  - {file}")

# Output file
output_file = 'ebay_merged_data.csv'

# Merge all CSV files
total_rows = 0
with open(output_file, 'w', newline='', encoding='utf-8') as outfile:
    writer = None
    header = None
    seller_feedback_idx = None
    sold_date_idx = None
    
    for i, file in enumerate(csv_files):
        category = determine_category(file)
        
        with open(file, 'r', encoding='utf-8') as infile:
            reader = csv.reader(infile)
            
            # For the first file, write the modified header
            if i == 0:
                header = next(reader)
                
                # Find seller_feedback and sold_date indices
                if 'seller_feedback' in header:
                    seller_feedback_idx = header.index('seller_feedback')
                if 'sold_date' in header:
                    sold_date_idx = header.index('sold_date')
                
                # Create new header with additional columns
                new_header = header.copy()
                new_header.insert(0, 'category')
                
                # Replace seller_feedback with 3 columns
                if seller_feedback_idx is not None:
                    # Adjust index because we added category at the beginning
                    adjusted_idx = seller_feedback_idx + 1
                    new_header[adjusted_idx] = 'seller_feedback_percentage'
                    new_header.insert(adjusted_idx + 1, 'seller_feedback_rating')
                    new_header.insert(adjusted_idx + 2, 'seller_feedback_count')
                
                writer = csv.writer(outfile)
                writer.writerow(new_header)
            else:
                # Skip header for subsequent files
                next(reader)
            
            # Write all data rows with transformations
            row_count = 0
            for row in reader:
                new_row = row.copy()
                
                # Add category at the beginning
                new_row.insert(0, category)
                
                # Split seller_feedback into 3 columns
                if seller_feedback_idx is not None:
                    adjusted_idx = seller_feedback_idx + 1
                    feedback_value = row[seller_feedback_idx]
                    percentage, rating, count = parse_seller_feedback(feedback_value)
                    
                    new_row[adjusted_idx] = percentage
                    new_row.insert(adjusted_idx + 1, rating)
                    new_row.insert(adjusted_idx + 2, count)
                
                # Clean sold_date
                if sold_date_idx is not None:
                    # Adjust for category column and seller_feedback columns
                    offset = 1  # category
                    if seller_feedback_idx is not None:
                        if sold_date_idx > seller_feedback_idx:
                            offset += 2  # two extra columns added
                    
                    final_sold_date_idx = sold_date_idx + offset
                    if final_sold_date_idx < len(new_row):
                        new_row[final_sold_date_idx] = clean_sold_date(new_row[final_sold_date_idx])
                
                writer.writerow(new_row)
                row_count += 1
            
            total_rows += row_count
            print(f"  {file}: {row_count} rows (category: {category})")

print(f"\nMerged {len(csv_files)} files into '{output_file}'")
print(f"Total rows: {total_rows}")

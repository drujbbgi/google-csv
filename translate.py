import pandas as pd
from googletrans import Translator
import re
import os
import asyncio
import time
import glob  # <-- New import for finding files

# --- 1. Configuration ---
# List of languages
LANGUAGES = {
    'es': 'Spanish',
    'de': 'Deutsch',
    'it': 'Italian',
    'pt': 'Portuguese-Brazil',
    'fr': 'French'
}

# List of columns to ALWAYS skip
COLUMNS_TO_SKIP_STATIC = ['SKU', 'Slug', 'Section']


# --- 2. Helper Functions ---
def is_url(text):
    """Check if a string is a URL."""
    if not isinstance(text, str):
        return False
    # Simple regex for http/https/ftp or www.
    return bool(re.match(r'^(http[s]?://|ftp://|www\.)', text))

async def translate_text(text, translator, lang_code):
    """
    Translate a single text string, skipping URLs, booleans, and empty values.
    """
    if pd.isna(text) or not isinstance(text, str):
        return text  # Return original if it's a number, boolean, or NaN

    if text.strip() == "" or is_url(text):
        return text  # Return original if empty string or a URL

    try:
        await asyncio.sleep(0.1) # Be nice to the API
        translated = await translator.translate(text, src='en', dest=lang_code)
        return translated.text
    except Exception as e:
        print(f"    - Error translating '{text[:20]}...': {e}")
        return text  # Return original on error

# --- 3. Main Script ---
async def main():
    
    # --- 4. Get Source Folder from User ---
    print("--- CSV Translation Script ---")
    source_folder_path = input("Please enter the full path to the folder containing your CSVs: ")

    if not os.path.isdir(source_folder_path):
        print(f"\nError: The path '{source_folder_path}' is not a valid folder.")
        return

    print(f"\nLooking for CSV files in: {source_folder_path}")

    # Find all .csv files in the specified folder
    csv_files_to_process = glob.glob(os.path.join(source_folder_path, "*.csv"))

    if not csv_files_to_process:
        print("No .csv files found in that folder.")
        return

    print(f"Found {len(csv_files_to_process)} CSV file(s) to translate.")
    translator = Translator()

    # --- 5. Loop Through Each CSV File ---
    for file_path in csv_files_to_process:
        # Get just the filename (e.g., "MyData.csv")
        file_name_with_ext = os.path.basename(file_path)
        # Get the name without extension (e.g., "MyData")
        base_filename = os.path.splitext(file_name_with_ext)[0]
        
        print(f"\n\n========================================================")
        print(f"Processing file: {file_name_with_ext}")
        print(f"========================================================")

        # --- 6. Load and Analyze This CSV ---
        try:
            df_original = pd.read_csv(file_path)
        except Exception as e:
            print(f"Error loading {file_name_with_ext}: {e}. Skipping this file.")
            continue # Skip to the next file

        # Create the dedicated output folder for this file
        output_folder_path = os.path.join(source_folder_path, base_filename)
        os.makedirs(output_folder_path, exist_ok=True)
        print(f"Translations will be saved to: '{output_folder_path}' folder")

        # Dynamically find columns to translate for *this* file
        cols_to_process = []
        print("\nAnalyzing columns for translation...")

        for col in df_original.columns:
            if col in COLUMNS_TO_SKIP_STATIC:
                print(f"  - Skipping (static list): '{col}'")
                continue
            if df_original[col].dtype != 'object':
                print(f"  - Skipping (non-text):    '{col}'")
                continue
                
            non_null_values = df_original[col].dropna()
            if not non_null_values.empty:
                all_are_urls = True
                has_any_text = False
                for val in non_null_values:
                    if isinstance(val, str) and val.strip() != "":
                        has_any_text = True
                        if not is_url(val):
                            all_are_urls = False
                            break
                if has_any_text and all_are_urls:
                    print(f"  - Skipping (URL-only):    '{col}'")
                    continue

            print(f"  + Translating (text):   '{col}'")
            cols_to_process.append(col)
            
        print(f"\nAnalysis complete. Found {len(cols_to_process)} columns to translate.")

        # --- 7. Translate and Save for Each Language ---
        for lang_code, lang_name in LANGUAGES.items():
            print(f"\n--- Starting translation to {lang_name} ({lang_code}) ---")
            df_translated = df_original.copy()

            for col in cols_to_process:
                print(f"  Translating column: '{col}'...")
                
                tasks = []
                for text in df_translated[col]:
                    tasks.append(translate_text(text, translator, lang_code))
                
                translated_texts = await asyncio.gather(*tasks)
                df_translated[col] = translated_texts

            # Save the file inside its dedicated folder
            output_filename_only = f"{base_filename}_{lang_code}.csv"
            full_output_path = os.path.join(output_folder_path, output_filename_only)
            df_translated.to_csv(full_output_path, index=False)
            print(f"Successfully saved translated file to: {full_output_path}")

    print("\n\nAll files processed! Translation complete.")

# --- 8. Entry Point ---
if __name__ == "__main__":
    asyncio.run(main())
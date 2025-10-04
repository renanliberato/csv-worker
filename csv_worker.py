#!/usr/bin/env python3

import argparse
import csv
import os
import requests
import shutil
import sys
from dotenv import load_dotenv

def main():
    parser = argparse.ArgumentParser(description='Process CSV with OpenRouter API')
    parser.add_argument('csv_path', help='Path to the CSV file')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--add-column', metavar='COLUMN', help='Add a new column with this name')
    group.add_argument('--edit-column', metavar='COLUMN', help='Edit an existing column with this name')
    parser.add_argument('--prompt', required=True, help='User prompt to send to the API')
    parser.add_argument('--system-prompt', default='You are a helpful assistant. Respond with only the direct answer to the query, no additional explanations or formatting.', help='System prompt for the API')
    parser.add_argument('--group-by', metavar='COLUMNS', help='Comma-separated list of columns to group by for batch processing')
    parser.add_argument('--output', '-o', help='Path to output CSV file (optional, preserves input if provided)')

    args = parser.parse_args()

    load_dotenv()
    api_key = os.getenv('OPENROUTER_API_KEY')
    if not api_key:
        print("Error: OPENROUTER_API_KEY environment variable not set")
        sys.exit(1)

    column_name = args.add_column or args.edit_column
    is_add = args.add_column is not None

    csv_path = args.output if args.output else args.csv_path
    if args.output:
        shutil.copy(args.csv_path, args.output)

    # Read CSV
    with open(csv_path, 'r', newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fieldnames = reader.fieldnames

    if not is_add and column_name not in fieldnames:
        print(f"Error: Column '{column_name}' does not exist")
        sys.exit(1)

    if is_add and column_name in fieldnames:
        print(f"Error: Column '{column_name}' already exists")
        sys.exit(1)

    if is_add:
        fieldnames = fieldnames + [column_name]

    # Process rows (grouped or individual)
    if args.group_by:
        # Group rows by specified columns
        group_columns = [col.strip() for col in args.group_by.split(',')]
        
        # Validate group columns exist
        for col in group_columns:
            if col not in fieldnames:
                print(f"Error: Group column '{col}' does not exist")
                sys.exit(1)
        
        # Group rows
        groups = {}
        for row in rows:
            group_key = tuple(row[col] for col in group_columns)
            if group_key not in groups:
                groups[group_key] = []
            groups[group_key].append(row)
        
        # Process each group
        for group_key, group_rows in groups.items():
            # Prepare batch data
            batch_data = []
            for i, row in enumerate(group_rows):
                row_data = ', '.join(f"{k}: {v}" for k, v in row.items())
                batch_data.append(f"Row {i+1}: {row_data}")
            
            batch_content = f"{args.prompt}\n\nBatch data:\n" + "\n".join(batch_data)
            
            # Adjust system prompt for batch processing
            batch_system_prompt = args.system_prompt + " You will receive multiple rows in a single request. Respond with a comma-separated list of answers, one for each row in the same order."
            
            response = requests.post(
                'https://openrouter.ai/api/v1/chat/completions',
                headers={
                    'Authorization': f'Bearer {api_key}',
                    'Content-Type': 'application/json'
                },
                json={
                    'model': 'google/gemini-2.5-flash-lite-preview-09-2025',
                    'messages': [
                        {'role': 'system', 'content': batch_system_prompt},
                        {'role': 'user', 'content': batch_content}
                    ]
                }
            )
            
            if response.status_code != 200:
                print(f"API error: {response.status_code} - {response.text}")
                sys.exit(1)
            
            result = response.json()
            print(result)
            content = result['choices'][0]['message']['content']
            
            # Parse comma-separated responses
            responses = [resp.strip() for resp in content.split(',')]
            
            # Assign responses back to rows
            if len(responses) != len(group_rows):
                print(f"Error: Expected {len(group_rows)} responses, got {len(responses)}")
                sys.exit(1)
            
            for row, resp in zip(group_rows, responses):
                row[column_name] = resp
            
            # Write back to CSV after each group
            with open(csv_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
    else:
        # Process each row individually
        for row in rows:
            row_data = ', '.join(f"{k}: {v}" for k, v in row.items())
            user_content = f"{args.prompt}\n\nRow data: {row_data}"

            response = requests.post(
                'https://openrouter.ai/api/v1/chat/completions',
                headers={
                    'Authorization': f'Bearer {api_key}',
                    'Content-Type': 'application/json'
                },
                json={
                    'model': 'google/gemini-2.5-flash-lite-preview-09-2025',
                    'messages': [
                        {'role': 'system', 'content': args.system_prompt},
                        {'role': 'user', 'content': user_content}
                    ]
                }
            )

            if response.status_code != 200:
                print(f"API error: {response.status_code} - {response.text}")
                sys.exit(1)

            result = response.json()
            print(result)
            content = result['choices'][0]['message']['content']
            row[column_name] = content.strip()

            # Write back to CSV after each row
            with open(csv_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)

    print("Processing complete")

if __name__ == '__main__':
    main()
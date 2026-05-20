import cv2
import numpy as np
import os
import json
from google.cloud import vision
from google.cloud import translate_v2 as translate
from typing import Dict, List, Tuple
import re

class MinimalFixTableExtractor:
    """Enhanced version with translation and structured output"""
    
    def __init__(self, credentials_path: str):
        self.credentials_path = credentials_path
        os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = credentials_path
        self.vision_client = vision.ImageAnnotatorClient()
        
        # Initialize translation client
        try:
            self.translate_client = translate.Client()
            self.translation_available = True
            print("✅ Translation client initialized")
        except Exception as e:
            print(f"⚠️ Translation not available: {e}")
            self.translation_available = False

    def translate_text(self, text: str) -> str:
        """Translate Kannada text to English"""
        if not self.translation_available or not text or text.strip() in ["No text found", "", "Error:"]:
            return text
        
        try:
            # Detect language first
            detection = self.translate_client.detect_language(text)
            
            # Only translate if it's Kannada or confidence is low
            if detection['language'] == 'kn' or detection['confidence'] < 0.8:
                result = self.translate_client.translate(
                    text, 
                    source_language='kn', 
                    target_language='en'
                )
                translated = result['translatedText']
                print(f"    🔄 '{text[:20]}...' → '{translated[:20]}...'")
                return translated
            else:
                return text  # Already in English
                
        except Exception as e:
            print(f"    ❌ Translation error: {e}")
            return text  # Return original if translation fails

    def manual_cell_detection(self, image: np.ndarray) -> List[Tuple[int, int, int, int]]:
        """Original working detection with small improvements"""
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Keep original threshold method that was working
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        
        # Keep original noise removal
        kernel = np.ones((2,2), np.uint8)
        cleaned = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
        
        # Keep original contour detection
        contours, _ = cv2.findContours(cleaned, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        
        cell_candidates = []
        
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            area = w * h
            
            # ONLY change: slightly wider size range and aspect ratio
            if 500 < area < 80000:  # Increased max from 50000 to 80000 for wide cells
                aspect_ratio = w / h if h > 0 else 0
                if 0.2 < aspect_ratio < 15:  # Increased max from 10 to 15 for wide cells
                    contour_area = cv2.contourArea(contour)
                    if contour_area > area * 0.5:  # Keep original threshold
                        cell_candidates.append((x, y, x+w, y+h, area))
        
        # Keep original sorting and limiting
        cell_candidates.sort(key=lambda x: x[4], reverse=True)
        
        # Keep original overlap removal but slightly more lenient
        filtered_cells = []
        for candidate in cell_candidates:
            x1, y1, x2, y2, area = candidate
            
            overlap = False
            for existing in filtered_cells:
                ex1, ey1, ex2, ey2 = existing
                
                overlap_x = max(0, min(x2, ex2) - max(x1, ex1))
                overlap_y = max(0, min(y2, ey2) - max(y1, ey1))
                overlap_area = overlap_x * overlap_y
                
                current_area = (x2 - x1) * (y2 - y1)
                # Slightly reduce overlap threshold from 0.3 to 0.25
                if overlap_area > current_area * 0.25:
                    overlap = True
                    break
            
            if not overlap:
                filtered_cells.append((x1, y1, x2, y2))
        
        return filtered_cells[:60]  # Increase limit from 50 to 60

    def smart_gap_filling(self, cells: List[Tuple[int, int, int, int]]) -> List[Tuple[int, int, int, int]]:
        """Smart gap filling - only add obvious missing cells"""
        if len(cells) < 10:  # Need decent number of cells to analyze
            return cells
        
        # Sort cells to analyze rows
        sorted_cells = sorted(cells, key=lambda c: (c[1], c[0]))
        
        # Group into rows
        rows = []
        current_row = [sorted_cells[0]]
        current_y = sorted_cells[0][1]
        
        for cell in sorted_cells[1:]:
            if abs(cell[1] - current_y) < 35:  # Same row
                current_row.append(cell)
            else:
                rows.append(current_row)
                current_row = [cell]
                current_y = cell[1]
        
        if current_row:
            rows.append(current_row)
        
        # Sort cells within rows
        for row in rows:
            row.sort(key=lambda c: c[0])
        
        # Only add cells for obvious gaps in main table rows
        additional_cells = []
        
        for row_idx, row in enumerate(rows):
            if len(row) >= 3:  # Only process rows with multiple cells
                for i in range(len(row) - 1):
                    current = row[i]
                    next_cell = row[i + 1]
                    
                    gap = next_cell[0] - current[2]  # Gap between cells
                    avg_width = (current[2] - current[0] + next_cell[2] - next_cell[0]) / 2
                    
                    # If gap is roughly one cell width, add a cell
                    if 0.8 * avg_width < gap < 2.0 * avg_width:
                        new_x1 = current[2] + 5
                        new_x2 = next_cell[0] - 5
                        new_y1 = current[1]
                        new_y2 = current[3]
                        
                        if new_x2 > new_x1 + 20:  # Ensure reasonable width
                            additional_cells.append((new_x1, new_y1, new_x2, new_y2))
        
        return cells + additional_cells

    def organize_cells_into_grid(self, cells: List[Tuple[int, int, int, int]]) -> Dict:
        """Keep original organization method - it was working"""
        if not cells:
            return {}
        
        cells_sorted = sorted(cells, key=lambda cell: (cell[1], cell[0]))
        
        rows = []
        current_row = [cells_sorted[0]]
        row_y = cells_sorted[0][1]
        
        for cell in cells_sorted[1:]:
            x1, y1, x2, y2 = cell
            
            # Keep original threshold
            if abs(y1 - row_y) < 30:
                current_row.append(cell)
            else:
                rows.append(current_row)
                current_row = [cell]
                row_y = y1
        
        if current_row:
            rows.append(current_row)
        
        for row in rows:
            row.sort(key=lambda cell: cell[0])
        
        grid_cells = {}
        for row_idx, row in enumerate(rows):
            for col_idx, cell in enumerate(row):
                cell_id = f"r{row_idx}_c{col_idx}"
                x1, y1, x2, y2 = cell
                grid_cells[cell_id] = {
                    'coordinates': (x1, y1, x2, y2),
                    'row': row_idx,
                    'col': col_idx,
                    'dimensions': (x2-x1, y2-y1)
                }
        
        return grid_cells

    def extract_text_from_cell(self, cell_image: np.ndarray) -> str:
        """Keep original OCR method"""
        try:
            if len(cell_image.shape) == 3:
                gray = cv2.cvtColor(cell_image, cv2.COLOR_BGR2GRAY)
            else:
                gray = cell_image
            
            gray = cv2.GaussianBlur(gray, (3, 3), 0)
            
            if gray.shape[0] < 40 or gray.shape[1] < 40:
                scale = max(40/gray.shape[0], 40/gray.shape[1])
                new_h = int(gray.shape[0] * scale)
                new_w = int(gray.shape[1] * scale)
                gray = cv2.resize(gray, (new_w, new_h), interpolation=cv2.INTER_CUBIC)
            
            _, buffer = cv2.imencode('.png', gray)
            image_bytes = buffer.tobytes()
            
            image = vision.Image(content=image_bytes)
            image_context = vision.ImageContext(language_hints=['kn', 'en'])
            response = self.vision_client.text_detection(image=image, image_context=image_context)
            
            if response.text_annotations:
                text = response.text_annotations[0].description.strip()
                text = ' '.join(text.split())
                return text if text else "No text found"
            else:
                return "No text found"
                
        except Exception as e:
            return f"Error: {str(e)}"

    def extract_structured_data(self, translated_texts: Dict) -> Dict:
        """Extract structured data from specific cells based on document type"""
        
        # Check document type based on r1_c0 content
        r1_c0_text = translated_texts.get('r1_c0', '').lower()
        
        print(f"🔍 Document type detection - r1_c0 contains: '{r1_c0_text}'")
        
        # Check if it's the first document type (contains district/bangalore info)
        if any(keyword in r1_c0_text for keyword in ['district', 'bangalore', 'city', 'ಜಿಲ್ಲೆ', 'ಬೆಂಗಳೂರು']):
            print("📋 Document Type 1: Bangalore City format")
            # Original mappings for first document type
            mappings = {
                'property_no': ['r5_c0'],  # Plot number cell
                'dimensions': ['r7_c1'],   # Dimension cell
                'north': ['r12_c0', 'r13_c0'],
                'east': ['r12_c1', 'r13_c1'], 
                'west': ['r12_c2', 'r13_c2'],
                'south': ['r12_c3', 'r13_c3']
            }
        else:
            print("📋 Document Type 2: Alternative format")
            # New mappings for second document type
            mappings = {
                'property_no': ['r5_c0'],     # Plot number 
                'east_west_dim': ['r11_c0'],  # East-West dimension
                'north_south_dim': ['r11_c1'], # North-South dimension (different cell)
                'north': ['r13_c2'],          # North
                'east': ['r13_c0'],           # East
                'west': ['r13_c1'],           # West  
                'south': ['r13_c3']           # South
            }
        
        # Extract data from specified cells
        extracted = {}
        for key, cell_ids in mappings.items():
            texts = []
            for cell_id in cell_ids:
                if cell_id in translated_texts:
                    text = translated_texts[cell_id]
                    if text and text not in ["No text found", "Error:"]:
                        texts.append(text)
            extracted[key] = ' '.join(texts) if texts else "Not found"
        
        # Parse plot number
        plot_text = extracted.get('property_no', '')
        plot_number = self.extract_number(plot_text)
        
        # Parse dimensions based on document type
        if 'dimensions' in extracted:
            # Type 1: Single cell with "12 X 18" format
            dim_text = extracted.get('dimensions', '')
            dimensions = self.parse_dimensions(dim_text)
        else:
            # Type 2: Separate cells for East-West and North-South
            ew_text = extracted.get('east_west_dim', '')
            ns_text = extracted.get('north_south_dim', '')
            
            # Extract individual dimension values
            ew_numbers = re.findall(r'\d+(?:\.\d+)?', ew_text)
            ns_numbers = re.findall(r'\d+(?:\.\d+)?', ns_text)
            
            dimensions = {
                "East-West": f"{ew_numbers[0]}" if ew_numbers else "Not specified",
                "North-South": f"{ns_numbers[0]}" if ns_numbers else "Not specified"
            }
        
        # Parse adjacent values
        adjacent = {
            'north': self.parse_adjacent(extracted.get('north', '')),
            'south': self.parse_adjacent(extracted.get('south', '')),
            'east': self.parse_adjacent(extracted.get('east', '')),
            'west': self.parse_adjacent(extracted.get('west', ''))
        }
        
        print(f"📊 Extracted data:")
        print(f"   Plot: {plot_number}")
        print(f"   Dimensions: {dimensions}")
        print(f"   Adjacent: {adjacent}")
        
        # Create structured output
        return {
            "property_no": {
                "plot_number": plot_number,
                "dimension": dimensions,
                "adjacent": adjacent
            }
        }

    def extract_number(self, text: str) -> int:
        """Extract first number from text"""
        numbers = re.findall(r'\d+', text)
        return int(numbers[0]) if numbers else None

    def parse_dimensions(self, text: str) -> Dict[str, str]:
        """Parse dimension text like '12 X 18' """
        # Look for patterns like "12 x 18", "12 X 18", "12×18"
        patterns = [
            r'(\d+(?:\.\d+)?)\s*[xX×]\s*(\d+(?:\.\d+)?)',
            r'(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return {
                    "East-West": f"{match.group(1)}",
                    "North-South": f"{match.group(2)}"
                }
        
        # Fallback: try to extract any two numbers
        numbers = re.findall(r'\d+(?:\.\d+)?', text)
        if len(numbers) >= 2:
            return {
                "East-West": f"{numbers[0]}",
                "North-South": f"{numbers[1]}"
            }
        
        return {
            "East-West": "Not specified",
            "North-South": "Not specified"
        }

    def parse_adjacent(self, text: str) -> str:
        """Parse adjacent plot - return plot number or 'Road' """
        if not text or text == "Not found":
            return "Not specified"
        
        # Check for road keywords
        road_keywords = ['road', 'street', 'path', 'ರಸ್ತೆ', 'ರೋಡ್', 'मार्ग']
        if any(keyword in text.lower() for keyword in road_keywords):
            return "Road"
        
        # Extract plot number
        numbers = re.findall(r'\d+', text)
        if numbers:
            return int(numbers[0])
        
        return text.strip()

    def create_minimal_visualization(self, original_img: np.ndarray, cells: Dict, output_dir: str):
        """Create clean visualization"""
        vis_img = original_img.copy()
        
        # Keep original color scheme
        colors = [(0, 255, 0), (255, 0, 0), (0, 0, 255), (255, 255, 0), (255, 0, 255)]
        
        for i, (cell_id, cell_data) in enumerate(cells.items()):
            x1, y1, x2, y2 = cell_data['coordinates']
            color = colors[i % len(colors)]
            
            cv2.rectangle(vis_img, (x1, y1), (x2, y2), color, 2)
            cv2.putText(vis_img, cell_id, (x1+5, y1+20), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        
        cv2.putText(vis_img, f"Enhanced: {len(cells)} cells found", 
                   (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
        
        vis_path = os.path.join(output_dir, 'enhanced_detection.png')
        cv2.imwrite(vis_path, vis_img)
        print(f"📊 Visualization saved: {vis_path}")

    def process_document_minimal_fix(self, image_path: str, output_dir: str = "enhanced_khata") -> Dict:
        """Enhanced processing with translation and structured output"""
        try:
            os.makedirs(output_dir, exist_ok=True)
            
            print(f"🏠 Enhanced Khata extraction: {os.path.basename(image_path)}")
            print("=" * 60)
            
            original_img = cv2.imread(image_path)
            if original_img is None:
                raise ValueError(f"Could not load image: {image_path}")
            
            print(f"📷 Image: {original_img.shape[1]}×{original_img.shape[0]}")
            
            # Step 1: Cell detection
            print("🔍 Detecting cells...")
            detected_cells = self.manual_cell_detection(original_img)
            print(f"📋 Initially detected: {len(detected_cells)} cells")
            
            # Step 2: Gap filling
            print("🔧 Smart gap filling...")
            filled_cells = self.smart_gap_filling(detected_cells)
            print(f"📈 After filling: {len(filled_cells)} cells")
            
            # Step 3: Organization
            print("📊 Organizing into grid...")
            cells = self.organize_cells_into_grid(filled_cells)
            print(f"🎯 Final cells: {len(cells)}")
            
            # Step 4: Visualization
            self.create_minimal_visualization(original_img, cells, output_dir)
            
            # Step 5: OCR and Translation
            print(f"\n🔤 OCR and Translation for {len(cells)} cells...")
            print("-" * 50)
            
            metadata = {}
            translated_texts = {}
            
            for cell_id, cell_data in cells.items():
                x1, y1, x2, y2 = cell_data['coordinates']
                cell_img = original_img[y1:y2, x1:x2]
                
                # Save cell image
                cell_path = os.path.join(output_dir, f"cell_{cell_id}.png")
                cv2.imwrite(cell_path, cell_img)
                
                # OCR
                original_text = self.extract_text_from_cell(cell_img)
                print(f"📝 {cell_id}: '{original_text[:30]}{'...' if len(original_text) > 30 else ''}'")
                
                # Translation
                translated_text = self.translate_text(original_text)
                
                # Save text file
                text_path = os.path.join(output_dir, f"cell_{cell_id}.txt")
                with open(text_path, 'w', encoding='utf-8') as f:
                    f.write(f"Original: {original_text}\nTranslated: {translated_text}")
                
                # Store metadata
                metadata[cell_id] = {
                    'image_file': f"cell_{cell_id}.png",
                    'text_file': f"cell_{cell_id}.txt",
                    'coordinates': cell_data['coordinates'],
                    'dimensions': cell_data['dimensions'],
                    'row': cell_data['row'],
                    'col': cell_data['col'],
                    'original_text': original_text,
                    'translated_text': translated_text
                }
                
                translated_texts[cell_id] = translated_text
            
            # Step 6: Create structured data
            print(f"\n🏗️ Creating structured output...")
            structured_data = self.extract_structured_data(translated_texts)
            
            # Step 7: Save outputs
            
            # Original metadata (unchanged format)
            metadata_path = os.path.join(output_dir, 'metadata.json')
            with open(metadata_path, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=2, ensure_ascii=False)
            
            # New structured format
            dataverify_path = os.path.join(output_dir, 'DataVerify.json')
            with open(dataverify_path, 'w', encoding='utf-8') as f:
                json.dump(structured_data, f, indent=2, ensure_ascii=False)
            
            # Results summary
            results_path = os.path.join(output_dir, 'results.txt')
            with open(results_path, 'w', encoding='utf-8') as f:
                f.write(f"ENHANCED KHATA EXTRACTION RESULTS\n")
                f.write("=" * 40 + "\n")
                f.write(f"Original detection: {len(detected_cells)}\n")
                f.write(f"After gap filling: {len(filled_cells)}\n")
                f.write(f"Final organized: {len(cells)}\n")
                f.write(f"Translation available: {self.translation_available}\n\n")
                
                f.write("TRANSLATED TEXTS:\n")
                f.write("-" * 20 + "\n")
                for cell_id, text in translated_texts.items():
                    f.write(f"{cell_id}: {text}\n")
            
            print(f"\n✅ Enhanced extraction complete!")
            print(f"📁 Output: {output_dir}")
            print(f"📊 Files created:")
            print(f"   📄 metadata.json - Complete cell data with translations")
            print(f"   🏠 DataVerify.json - Structured property data")
            print(f"   📋 results.txt - Summary")
            
            # Print structured output
            print(f"\n📋 STRUCTURED OUTPUT (DataVerify.json):")
            print("=" * 50)
            print(json.dumps(structured_data, indent=2, ensure_ascii=False))
            
            return {
                'success': True,
                'cells_extracted': len(cells),
                'initial_detected': len(detected_cells),
                'after_filling': len(filled_cells),
                'metadata': metadata,
                'structured_data': structured_data,
                'output_dir': output_dir
            }
            
        except Exception as e:
            print(f"❌ Error: {str(e)}")
            return {'success': False, 'error': str(e)}


# Usage
if __name__ == "__main__":
    credentials_path = "/Users/nityareddy/Desktop/CS/projects/MINI_PROJECT/kannadaOCR/khataExtraction/causal-medium-489413-b7-7d79618b9d49.json"
    extractor = MinimalFixTableExtractor(credentials_path)
    
    image_path = "/Users/nityareddy/Desktop/CS/projects/MINI_PROJECT/khata/9.jpg"
    
    print("🏠 ENHANCED KHATA EXTRACTION")
    print("New Features:")
    print("✓ Keeps original working cell detection")
    print("✓ Translates Kannada to English")
    print("✓ Creates structured JSON (DataVerify.json)")
    print("✓ Maintains original metadata.json")
    print("✓ Extracts specific cells for property data")
    print()
    
    results = extractor.process_document_minimal_fix(image_path, "/Users/nityareddy/Desktop/Recovered_Desktop/MINI_PROJECT/kannadaOCR/khataExtraction/Mainresult/1")
    
    if results['success']:
        print(f"\n🎉 ENHANCED SUCCESS!")
        print(f"📊 Pipeline: {results['initial_detected']} → {results['after_filling']} → {results['cells_extracted']}")
        print(f"📁 Check: {results['output_dir']}")
        print("\n💡 Two JSON files created:")
        print("   📄 metadata.json - Complete cell data with original & translated text")
        print("   🏠 DataVerify.json - Structured property data in your requested format")
    else:
        print(f"❌ Failed: {results['error']}")
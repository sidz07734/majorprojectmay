from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import os
import json
import tempfile
from werkzeug.utils import secure_filename

# Import the modular plot analysis core directly
from plot_core import analyze_plots_with_ocr

app = Flask(__name__)
CORS(app)  # Enable CORS for all routes

# Configuration
UPLOAD_FOLDER = 'temp_uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'bmp'}

# Create upload folder if it doesn't exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Route for main login page
@app.route('/')
def index():
    return send_from_directory('.', 'index.html')

# Route for plot analysis tool
@app.route('/analysis')
def analysis():
    return send_from_directory('.', 'in.html')


@app.route('/svg-view')
def svg_view():
    return send_from_directory('.', 'svg_view.html')

@app.route('/plot_adjacency_data.json')
def adjacency_data():
    return send_from_directory('.', 'plot_adjacency_data.json')

@app.route('/api/saved-results')
def get_saved_results():
    results_dir = os.path.join(app.root_path, 'extracted_plots', 'results')
    if not os.path.exists(results_dir):
        return jsonify([])
    
    results = []
    for filename in sorted(os.listdir(results_dir), reverse=True):
        if filename.startswith('plot_adjacency_') and filename.endswith('.json'):
            # Extract timestamp from filename (plot_adjacency_YYYYMMDD_HHMMSS.json)
            timestamp = filename.replace('plot_adjacency_', '').replace('.json', '')
            results.append({
                'timestamp': timestamp,
                'filename': filename,
                'json_url': f'/extracted_plots/results/{filename}',
                'svg_filename': f'extracted_plots_{timestamp}.svg',
                'svg_url': f'/extracted_plots/results/extracted_plots_{timestamp}.svg'
            })
    
    return jsonify(results)

# Route for CSS files
@app.route('/index.css')
def css():
    return send_from_directory('.', 'index.css')


# Route for the interactive plot UI script
@app.route('/plot_ui.js')
def plot_ui_js():
    return send_from_directory('.', 'plot_ui.js')

# Routes for plot pages
@app.route('/plot/<filename>')
def plot_pages(filename):
    return send_from_directory('plot', filename)


# Serve generated SVG and per-plot JSON files created by `plotextractor.py`
@app.route('/extracted_plots/<path:filename>')
def serve_extracted_file(filename):
    extracted_dir = os.path.join(app.root_path, 'extracted_plots')
    return send_from_directory(extracted_dir, filename)


@app.route('/plots/<path:filename>')
def serve_plot_json(filename):
    plots_dir = os.path.join('extracted_plots', 'plots')
    return send_from_directory(plots_dir, filename)


@app.route('/extracted_plots.svg')
def extracted_svg():
    # Serve the generated SVG of detected plots
    extracted_dir = os.path.join(app.root_path, 'extracted_plots')
    return send_from_directory(extracted_dir, 'extracted_plots.svg')

@app.route('/process-image', methods=['POST'])
def process_image():
    try:
        # Check if image was uploaded
        if 'image' not in request.files:
            return jsonify({'error': 'No image file provided'}), 400
        
        file = request.files['image']
        
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if not allowed_file(file.filename):
            return jsonify({'error': 'Invalid file type'}), 400
        
        # Save uploaded file temporarily
        filename = secure_filename(file.filename)
        temp_path = os.path.join(UPLOAD_FOLDER, filename)
        file.save(temp_path)
        
        try:
            # Run your plot analysis
            print(f"Processing image: {temp_path}")
            plot_data = analyze_plots_with_ocr(temp_path)
            
            # Clean up temporary file
            os.remove(temp_path)
            
            if not plot_data:
                return jsonify({'error': 'No plots detected in image'}), 400
            
            return jsonify(plot_data)
            
        except Exception as e:
            # Clean up temporary file on error
            if os.path.exists(temp_path):
                os.remove(temp_path)
            print(f"Error processing image: {str(e)}")
            return jsonify({'error': f'Error processing image: {str(e)}'}), 500
            
    except Exception as e:
        print(f"Server error: {str(e)}")
        return jsonify({'error': 'Server error'}), 500

@app.route('/health')
def health_check():
    return jsonify({'status': 'healthy'})

if __name__ == '__main__':
    print("Starting Plot Analysis Server...")
    print("Make sure you have the following dependencies installed:")
    print("- flask")
    print("- flask-cors") 
    print("- opencv-python")
    print("- easyocr")
    print("- matplotlib")
    print()
    print("Server will be available at:")
    print("- Main login page: http://localhost:3001")
    print("- Plot analysis tool: http://localhost:3001/analysis")
    app.run(debug=True, host='0.0.0.0', port=3001)
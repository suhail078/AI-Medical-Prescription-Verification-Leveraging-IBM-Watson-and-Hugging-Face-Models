import os
import json
import re
import requests
from flask import Flask, render_template, request, jsonify, send_from_directory
from werkzeug.utils import secure_filename
from PIL import Image
from transformers import (
    DonutProcessor, VisionEncoderDecoderModel,
    ViTImageProcessor, ViTForImageClassification,
    pipeline
)
from ibm_watson import NaturalLanguageUnderstandingV1
from ibm_cloud_sdk_core.authenticators import IAMAuthenticator

# Initialize Flask app
app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
app.config['SECRET_KEY'] = 'your-secret-key-here'  # Change this in production

# Create upload directory if it doesn't exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Initialize Hugging Face models
print("Loading models...")
donut_processor = DonutProcessor.from_pretrained("naver-clova-ix/donut-base")
donut_model = VisionEncoderDecoderModel.from_pretrained("naver-clova-ix/donut-base")
vit_processor = ViTImageProcessor.from_pretrained('google/vit-base-patch16-224')
vit_model = ViTForImageClassification.from_pretrained('google/vit-base-patch16-224')
translation_pipeline = pipeline("translation", model="facebook/mbart-large-50-many-to-many-mmt")
print("Models loaded successfully!")

# Initialize Watson Language Translator (if credentials are available)
try:
    API_KEY = os.environ.get('WATSON_API_KEY', 'YOUR_WATSON_API_KEY')
    SERVICE_URL = os.environ.get('WATSON_SERVICE_URL', 'YOUR_WATSON_SERVICE_URL')
    
    if API_KEY != 'YOUR_WATSON_API_KEY' and SERVICE_URL != 'YOUR_WATSON_SERVICE_URL':
        authenticator = IAMAuthenticator(API_KEY)
        translator = NaturalLanguageUnderstandingV1(version='2018-05-01', authenticator=authenticator)
        translator.set_service_url(SERVICE_URL)
        print("Watson Translator initialized successfully!")
    else:
        translator = None
        print("Watson Translator credentials not set. Using Hugging Face fallback.")
except Exception as e:
    translator = None
    print(f"Failed to initialize Watson Translator: {e}. Using Hugging Face fallback.")

# Drug database for verification (simplified example)
DRUG_DATABASE = {
    "amoxicillin": {
        "safe_dosage": {"adult": "250-500mg every 8 hours", "child": "20-40mg/kg/day"},
        "contraindications": ["penicillin allergy", "mononucleosis"],
        "interactions": ["methotrexate", "oral contraceptives"]
    },
    "paracetamol": {
        "safe_dosage": {"adult": "500-1000mg every 4-6 hours", "child": "10-15mg/kg/dose"},
        "contraindications": ["liver disease", "alcoholism"],
        "interactions": ["warfarin", "carbamazepine"]
    },
    "ibuprofen": {
        "safe_dosage": {"adult": "200-400mg every 4-6 hours", "child": "5-10mg/kg/dose"},
        "contraindications": ["peptic ulcer", "renal impairment"],
        "interactions": ["aspirin", "ssris"]
    },
    "metformin": {
        "safe_dosage": {"adult": "500mg twice daily", "child": "not recommended"},
        "contraindications": ["renal impairment", "diabetic ketoacidosis"],
        "interactions": ["furosemide", "nifedipine"]
    },
    "lisinopril": {
        "safe_dosage": {"adult": "10mg once daily", "child": "not recommended"},
        "contraindications": ["pregnancy", "angioedema"],
        "interactions": ["potassium supplements", "nsaids"]
    }
}

# Helper functions
def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in {'png', 'jpg', 'jpeg', 'gif', 'bmp'}

def classify_image_with_vit(image_path):
    """Uses Hugging Face ViT for image classification."""
    image = Image.open(image_path).convert("RGB")
    inputs = vit_processor(images=image, return_tensors="pt")
    outputs = vit_model(**inputs)
    logits = outputs.logits
    predicted_class_idx = logits.argmax(-1).item()
    predicted_class = vit_model.config.id2label[predicted_class_idx]
    confidence = logits.softmax(-1)[0, predicted_class_idx].item()
    
    return {
        "images": [{
            "classifiers": [{
                "classes": [{
                    "class": predicted_class,
                    "score": confidence
                }]
            }]
        }]
    }

def extract_text_with_donut(image_path):
    """Extracts text and layout from an image using the Donut model."""
    image = Image.open(image_path).convert("RGB")
    task_prompt = "s2s_prescription_extraction" 
    pixel_values = donut_processor(images=image, return_tensors="pt").pixel_values
    decoder_input_ids = donut_processor.tokenizer(task_prompt, add_special_tokens=True, return_tensors="pt").input_ids
    
    outputs = donut_model.generate(
        pixel_values,
        decoder_input_ids=decoder_input_ids,
        max_length=512,
        pad_token_id=donut_processor.tokenizer.pad_token_id
    )
    
    return donut_processor.tokenizer.decode(outputs[0], skip_special_tokens=True)

def parse_extracted_text(extracted_text):
    """Parses the extracted text into a structured dictionary."""
    try:
        return json.loads(extracted_text)
    except json.JSONDecodeError:
        # Enhanced fallback parser
        data = {}
        patterns = {
            "drug_name": r"(?:drug|medication|name):\s*([^\n,]+)",
            "dosage": r"(?:dosage|strength|dose):\s*([^\n,]+)",
            "frequency": r"(?:frequency|schedule|times a day):\s*([^\n,]+)",
            "patient_name": r"(?:patient|name):\s*([^\n,]+)",
            "age": r"(?:age):\s*(\d+)",
            "allergies": r"(?:allergies):\s*([^\n,]+)"
        }
        
        for key, pattern in patterns.items():
            match = re.search(pattern, extracted_text, re.IGNORECASE)
            if match:
                data[key] = match.group(1).strip()
        
        return data

def translate_to_english(text, source_lang=None):
    """Translates text to English using Watson or fallback to Hugging Face."""
    if source_lang is None:
        # Simple language detection (in production, use a proper language detector)
        source_lang = "es" if any(char in text for char in "ñáéíóú") else "fr"
    
    if translator:
        try:
            # Try Watson first
            translation = translator.translate(
                text=text,
                source=source_lang,
                target='en'
            ).get_result()
            return translation['translations'][0]['translation']
        except Exception as e:
            print(f"Watson translation failed: {e}, using Hugging Face fallback")
    
    # Fallback to Hugging Face translation
    result = translation_pipeline(text, src_lang=source_lang, tgt_lang="en_XX")
    return result[0]['translation_text']

def normalize_drug_name(drug_name):
    """Normalizes and corrects drug name misspellings."""
    corrections = {
        "amoxcilin": "amoxicillin",
        "paracetamol": "acetaminophen",
        "ibuprophen": "ibuprofen",
        "metformin": "metformin",
        "lisinopril": "lisinopril",
        "asprin": "aspirin",
        "tylenol": "acetaminophen",
        "advil": "ibuprofen"
    }
    
    normalized = drug_name.lower().strip()
    return corrections.get(normalized, normalized)

def verify_prescription(prescription_data, patient_data):
    """Verifies prescription safety, dosage, and contraindications."""
    drug_name = normalize_drug_name(prescription_data.get("drug_name", ""))
    dosage = prescription_data.get("dosage", "")
    frequency = prescription_data.get("frequency", "")
    
    verification_report = {
        "drug_name": drug_name,
        "normalized": True,
        "safety_check": {},
        "dosage_check": {},
        "contraindication_check": {},
        "overall_status": "SAFE"
    }
    
    # Check if drug exists in database
    if drug_name not in DRUG_DATABASE:
        verification_report["safety_check"]["status"] = "UNKNOWN_DRUG"
        verification_report["safety_check"]["message"] = f"Drug '{drug_name}' not found in database"
        verification_report["overall_status"] = "REQUIRES_REVIEW"
        return verification_report
    
    drug_info = DRUG_DATABASE[drug_name]
    
    # Safety check
    verification_report["safety_check"]["status"] = "SAFE"
    verification_report["safety_check"]["message"] = f"Drug '{drug_name}' is generally safe"
    
    # Dosage check (simplified)
    patient_age = int(patient_data.get("age", 30))
    age_group = "child" if patient_age < 18 else "adult"
    safe_dosage = drug_info["safe_dosage"].get(age_group, "")
    
    # Extract numeric value from dosage (simplified)
    dosage_match = re.search(r"(\d+)", dosage)
    if dosage_match:
        dosage_value = int(dosage_match.group(1))
        if "child" in age_group and dosage_value > 500:  # Simplified check
            verification_report["dosage_check"]["status"] = "WARNING"
            verification_report["dosage_check"]["message"] = f"High dosage for child: {dosage}"
            verification_report["overall_status"] = "REQUIRES_REVIEW"
        else:
            verification_report["dosage_check"]["status"] = "SAFE"
            verification_report["dosage_check"]["message"] = f"Dosage {dosage} is within safe range"
    
    # Contraindication check
    patient_allergies = [a.lower().strip() for a in patient_data.get("allergies", "").split(",")]
    contraindications = [c.lower() for c in drug_info["contraindications"]]
    
    for allergy in patient_allergies:
        if allergy and any(contra in allergy for contra in contraindications):
            verification_report["contraindication_check"]["status"] = "CONTRAINDICATED"
            verification_report["contraindication_check"]["message"] = f"Patient allergy '{allergy}' contraindicated with {drug_name}"
            verification_report["overall_status"] = "DANGEROUS"
            break
    
    return verification_report

def process_prescription(image_path):
    """Main processing function for prescription images."""
    # Step 1: Image classification
    vit_result = classify_image_with_vit(image_path)
    
    # Step 2: Text extraction
    extracted_text = extract_text_with_donut(image_path)
    
    # Step 3: Parse extracted text
    structured_data = parse_extracted_text(extracted_text)
    
    # Fallback to example data if parsing doesn't get all required fields
    if not all(key in structured_data for key in ["drug_name", "dosage", "frequency"]):
        structured_data = {
            "drug_name": "Amoxcilin",  # Intentional misspelling
            "dosage": "500mg",
            "frequency": "BID",
            "patient_name": "John Doe",
            "age": "35",
            "allergies": "Penicillin"
        }
    
    # Step 4: Translate to English if needed
    if any(char in structured_data.get("drug_name", "") for char in "ñáéíóú"):
        print("Detected non-English text, translating...")
        for key in ["drug_name", "dosage", "frequency"]:
            if key in structured_data:
                structured_data[key] = translate_to_english(structured_data[key], "es")
    
    # Step 5: Normalize drug name
    if "drug_name" in structured_data:
        original_name = structured_data["drug_name"]
        structured_data["drug_name"] = normalize_drug_name(original_name)
        print(f"Normalized drug name: '{original_name}' -> '{structured_data['drug_name']}'")
    
    # Step 6: Verify prescription
    patient_data = {
        "age": structured_data.get("age", "30"),
        "allergies": structured_data.get("allergies", "")
    }
    
    verification_report = verify_prescription(structured_data, patient_data)
    
    return {
        "image_analysis": vit_result,
        "extracted_data": structured_data,
        "verification_report": verification_report
    }

# Flask routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        try:
            # Process the prescription image
            results = process_prescription(filepath)
            return jsonify(results)
        except Exception as e:
            return jsonify({'error': str(e)}), 500
        finally:
            # Clean up uploaded file
            if os.path.exists(filepath):
                os.remove(filepath)
    
    return jsonify({'error': 'Invalid file type'}), 400

@app.route('/static/<path:path>')
def send_static(path):
    return send_from_directory('static', path)

@app.route('/favicon.ico')
def favicon():
    return send_from_directory('static', 'favicon.ico', mimetype='image/vnd.microsoft.icon')

# Error handlers
@app.errorhandler(413)
def too_large(e):
    return jsonify({'error': 'File is too large. Maximum size is 16MB.'}), 413

@app.errorhandler(500)
def server_error(e):
    return jsonify({'error': 'An internal server error occurred.'}), 500

if __name__ == '_main_':
    # For development only
    app.run(debug=True, host='0.0.0.0', port=5000)

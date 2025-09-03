document.addEventListener('DOMContentLoaded', function() {
    const uploadForm = document.getElementById('upload-form');
    const loadingSpinner = document.getElementById('loading');
    const errorMessage = document.getElementById('error-message');
    const resultsContainer = document.getElementById('results');
    const extractedDataElement = document.getElementById('extracted-data');
    const verificationReportElement = document.getElementById('verification-report');

    uploadForm.addEventListener('submit', function(e) {
        e.preventDefault();
        
        const fileInput = document.getElementById('file-upload');
        const file = fileInput.files[0];
        
        if (!file) {
            showError('Please select a file');
            return;
        }
        
        // Show loading spinner
        loadingSpinner.classList.remove('d-none');
        errorMessage.classList.add('d-none');
        resultsContainer.classList.add('d-none');
        
        const formData = new FormData();
        formData.append('file', file);
        
        fetch('/upload', {
            method: 'POST',
            body: formData
        })
        .then(response => {
            if (!response.ok) {
                return response.json().then(err => { throw err; });
            }
            return response.json();
        })
        .then(data => {
            // Display results
            extractedDataElement.textContent = JSON.stringify(data.extracted_data, null, 2);
            verificationReportElement.textContent = JSON.stringify(data.verification_report, null, 2);
            resultsContainer.classList.remove('d-none');
        })
        .catch(error => {
            showError(error.error || 'An error occurred during processing');
        })
        .finally(() => {
            loadingSpinner.classList.add('d-none');
        });
    });
    
    function showError(message) {
        errorMessage.textContent = message;
        errorMessage.classList.remove('d-none');
    }
});
document.addEventListener('DOMContentLoaded', () => {
    const uploadArea = document.getElementById('uploadArea');
    const fileInput = document.getElementById('fileInput');
    const previewImage = document.getElementById('previewImage');
    const uploadedPreview = document.getElementById('uploadedPreview');
    const previewThumbnail = document.getElementById('previewThumbnail');
    const changePhotoBtn = document.getElementById('changePhotoBtn');
    const estimateBtn = document.getElementById('estimateBtn');
    const uploadSection = document.getElementById('uploadSection');
    const loadingSection = document.getElementById('loadingSection');
    const resultsSection = document.getElementById('resultsSection');
    const errorSection = document.getElementById('errorSection');
    const newEstimateBtn = document.getElementById('newEstimateBtn');
    const retryBtn = document.getElementById('retryBtn');

    let currentFile = null;
    let lastTextEstimate = '';

    uploadArea.addEventListener('click', () => { fileInput.click(); });

    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) handleFile(e.target.files[0]);
    });

    uploadArea.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadArea.classList.add('drag-active');
    });

    uploadArea.addEventListener('dragleave', () => {
        uploadArea.classList.remove('drag-active');
    });

    uploadArea.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadArea.classList.remove('drag-active');
        if (e.dataTransfer.files.length > 0) handleFile(e.dataTransfer.files[0]);
    });

    changePhotoBtn.addEventListener('click', () => { resetUpload(); fileInput.click(); });

    estimateBtn.addEventListener('click', () => { if (currentFile) analyzeImage(currentFile); });

    newEstimateBtn.addEventListener('click', () => { resetAll(); });
    retryBtn.addEventListener('click', () => { resetAll(); });

    function handleFile(file) {
        const validTypes = ['image/jpeg', 'image/png', 'image/webp', 'image/gif'];
        if (!validTypes.includes(file.type)) {
            alert('Please upload a valid image file (JPG, PNG, WEBP, GIF)');
            return;
        }
        if (file.size > 16 * 1024 * 1024) {
            alert('File is too large. Maximum size is 16MB.');
            return;
        }
        currentFile = file;
        const reader = new FileReader();
        reader.onload = (e) => {
            const imageUrl = e.target.result;
            previewImage.src = imageUrl;
            previewThumbnail.src = imageUrl;
            previewImage.hidden = false;
            uploadedPreview.hidden = false;
        };
        reader.readAsDataURL(file);
    }

    function resetUpload() {
        currentFile = null;
        fileInput.value = '';
        previewImage.src = '';
        previewImage.hidden = true;
        uploadedPreview.hidden = true;
    }

    function resetAll() {
        resetUpload();
        lastTextEstimate = '';
        uploadSection.hidden = false;
        loadingSection.hidden = true;
        resultsSection.hidden = true;
        errorSection.hidden = true;
    }

    function showLoading() {
        uploadSection.hidden = true;
        resultsSection.hidden = true;
        errorSection.hidden = true;
        loadingSection.hidden = false;
    }

    function showResults(data) {
        loadingSection.hidden = true;
        errorSection.hidden = true;
        uploadSection.hidden = true;
        resultsSection.hidden = false;

        lastTextEstimate = data.text_estimate || '';

        const complexityBadge = document.getElementById('complexityBadge');
        complexityBadge.textContent = data.complexity;
        complexityBadge.className = 'result-badge';
        if (data.complexity.includes('Level 1') || data.complexity.includes('Simple')) {
            complexityBadge.classList.add('level-1');
        } else if (data.complexity.includes('Level 2') || data.complexity.includes('Medium')) {
            complexityBadge.classList.add('level-2');
        } else if (data.complexity.includes('Level 3') || data.complexity.includes('Complex')) {
            complexityBadge.classList.add('level-3');
        } else if (data.complexity.includes('Custom')) {
            complexityBadge.classList.add('custom');
        }

        document.getElementById('nailCountBadge').textContent =
            `${data.nail_count} nail${data.nail_count !== 1 ? 's' : ''}`;

        const currency = data.currency || '¥';
        const low = data.estimate_low.toLocaleString();
        const high = data.estimate_high.toLocaleString();
        document.getElementById('priceRange').textContent =
            `${currency}${low} \u2013 ${currency}${high}`;

        const includedList = document.getElementById('includedList');
        includedList.innerHTML = '';
        const baseItem = document.createElement('li');
        baseItem.textContent = `${capitalizeFirst(data.service_type || 'manicure')}: ${currency}${data.base_price.toLocaleString()}`;
        includedList.appendChild(baseItem);

        if (data.design_details && data.design_details.length > 0) {
            data.design_details.forEach(detail => {
                const li = document.createElement('li');
                li.textContent = detail;
                includedList.appendChild(li);
            });
        }

        const addonsGroup = document.getElementById('addonsGroup');
        const addonsList = document.getElementById('addonsList');
        addonsList.innerHTML = '';
        if (data.addon_details && data.addon_details.length > 0) {
            addonsGroup.hidden = false;
            data.addon_details.forEach(addon => {
                const li = document.createElement('li');
                li.textContent = addon;
                addonsList.appendChild(li);
            });
        } else {
            addonsGroup.hidden = true;
        }

        const notesList = document.getElementById('notesList');
        notesList.innerHTML = '';
        if (data.notes && data.notes.length > 0) {
            data.notes.forEach(note => {
                const li = document.createElement('li');
                li.textContent = note;
                notesList.appendChild(li);
            });
        }

        document.getElementById('disclaimerText').textContent = data.disclaimer;

        const textActions = document.getElementById('textActions');
        if (lastTextEstimate) {
            textActions.hidden = false;
        } else {
            textActions.hidden = true;
        }

        const textPreview = document.getElementById('textEstimatePreview');
        if (textPreview) {
            textPreview.textContent = lastTextEstimate;
        }
    }

    function copyTextEstimate() {
        if (!lastTextEstimate) return;
        navigator.clipboard.writeText(lastTextEstimate).then(() => {
            const btn = document.getElementById('copyTextBtn');
            const orig = btn.textContent;
            btn.textContent = 'Copied!';
            btn.style.background = 'var(--color-success)';
            btn.style.borderColor = 'var(--color-success)';
            setTimeout(() => {
                btn.textContent = orig;
                btn.style.background = 'var(--color-surface)';
                btn.style.borderColor = 'var(--color-primary)';
            }, 2000);
        }).catch(() => {
            alert('Failed to copy. Please try again.');
        });
    }

    function downloadTextEstimate() {
        if (!lastTextEstimate) return;
        const blob = new Blob([lastTextEstimate], { type: 'text/plain;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'nail-art-estimate.txt';
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    }

    window.copyTextEstimate = copyTextEstimate;
    window.downloadTextEstimate = downloadTextEstimate;

    function showError(title, message) {
        loadingSection.hidden = true;
        resultsSection.hidden = true;
        uploadSection.hidden = true;
        errorSection.hidden = false;
        document.getElementById('errorTitle').textContent = title || 'Unable to Estimate';
        document.getElementById('errorMessage').textContent = message || 'Something went wrong. Please try again.';
    }

    async function analyzeImage(file) {
        showLoading();
        const formData = new FormData();
        formData.append('image', file);

        try {
            const response = await fetch('/api/analyze', {
                method: 'POST',
                body: formData
            });

            const data = await response.json();

            if (!response.ok) {
                if (response.status === 413) {
                    showError('File Too Large', 'The image file is too large. Please upload a smaller image (max 16MB).');
                } else {
                    showError('Server Error', data.error || 'Unable to process request. Please try again.');
                }
                return;
            }

            if (data.success) {
                showResults(data);
            } else {
                showError('Unable to Estimate', data.error || 'Could not analyze this image.');
            }
        } catch (error) {
            console.error('Analysis error:', error);
            showError('Connection Error', 'Unable to reach the server. Please check your internet connection.');
        }
    }

    function capitalizeFirst(str) {
        return str.replace(/\b\w/g, c => c.toUpperCase());
    }
});

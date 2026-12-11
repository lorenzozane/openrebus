// Global variables
let canvas;
let currentRebus = null;
let originalImage = null;

// DOM elements
const dropArea = document.getElementById('drop-area');
const canvasWrapper = document.getElementById('canvas-wrapper');
const fileInput = document.getElementById('file-input');
const uploadButton = document.getElementById('upload-button');
const addTextButton = document.getElementById('add-text-button');
const clearButton = document.getElementById('clear-button');
const textInput = document.getElementById('text-input');
const submitButton = document.getElementById('submit-button');
const notification = document.getElementById('notification');
const difficultyDisplay = document.getElementById('difficulty-display');
const spinner = document.getElementById('loading-spinner');



// Initialize canvas
function initCanvas() {
	canvas = new fabric.Canvas('drawing-canvas', {
		width: 800,
		height: 400,
		backgroundColor: '#262626'
	});

	// Make canvas responsive
	window.addEventListener('resize', resizeCanvas);

	function resizeCanvas() {
		if (!originalImage) return;

		const maxWidth = Math.min(800, window.innerWidth - 60);
		const scaleFactor = maxWidth / originalImage.width;

		if (originalImage.width > maxWidth) {
			canvas.setWidth(maxWidth);
			canvas.setHeight(originalImage.height * scaleFactor);
			canvas.setZoom(scaleFactor);
		} else {
			canvas.setWidth(originalImage.width);
			canvas.setHeight(originalImage.height);
			canvas.setZoom(1);
		}

		canvas.renderAll();
	}
}

// Initialize the app
function init() {
	initCanvas();
	setupEventListeners();
	loadRebus();
}

// Setup event listeners
function setupEventListeners() {
	// Drag and drop functionality
	['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
		dropArea.addEventListener(eventName, preventDefaults, false);
	});

	function preventDefaults(e) {
		e.preventDefault();
		e.stopPropagation();
	}

	['dragenter', 'dragover'].forEach(eventName => {
		dropArea.addEventListener(eventName, highlight, false);
	});

	['dragleave', 'drop'].forEach(eventName => {
		dropArea.addEventListener(eventName, unhighlight, false);
	});

	function highlight() {
		dropArea.classList.add('highlight');
	}

	function unhighlight() {
		dropArea.classList.remove('highlight');
	}

	// Handle file drop
	dropArea.addEventListener('drop', handleDrop, false);

	function handleDrop(e) {
		const dt = e.dataTransfer;
		const files = dt.files;
		handleFiles(files);
	}

	// Handle file upload via button
	uploadButton.addEventListener('click', () => {
		fileInput.click();
	});

	fileInput.addEventListener('change', (e) => {
		handleFiles(e.target.files);
	});

	// Add text to canvas
	addTextButton.addEventListener('click', addTextToCanvas);

	// Also add text on Enter key while typing in the input
	textInput.addEventListener('keydown', (e) => {
		if (e.key === 'Enter') {
			e.preventDefault();
			if (!addTextButton.disabled) {
				addTextToCanvas();
			}
		}
	});

	// Clear canvas
	clearButton.addEventListener('click', resetCanvas);

	// Submit annotation
	submitButton.addEventListener('click', submitAnnotation);

    // Add paste event listener
    document.addEventListener('paste', handlePaste);
}

// Handle pasted image
function handlePaste(e) {
    // Skip if drop area is not visible (canvas already has an image)
    if (dropArea.style.display === 'none') return;

    const clipboardItems = e.clipboardData.items;
    let imageItem = null;

    // Find image item in clipboard data
    for (let i = 0; i < clipboardItems.length; i++) {
        if (clipboardItems[i].type.indexOf('image') !== -1) {
            imageItem = clipboardItems[i];
            break;
        }
    }

    // If image found, process it
    if (imageItem) {
        const blob = imageItem.getAsFile();

        // Create a File object equivalent for our handler
        const file = new File([blob], "pasted-image.png", { type: blob.type });

        // Process the pasted image using existing file handling
        handleFiles([file]);

        e.preventDefault();
    }
}

// Handle uploaded files
function handleFiles(files) {
	if (files.length === 0) return;

	const file = files[0];
	if (!file.type.match('image.*')) {
		alert('Please upload an image file');
		return;
	}

	spinner.style.display = 'block';

	const reader = new FileReader();
	reader.onload = (e) => {
		fabric.Image.fromURL(e.target.result, (img) => {
			spinner.style.display = 'none';

			// Save original image for reset functionality
			originalImage = img;

			// Scale image to fit canvas
			const maxWidth = 800;
			const maxHeight = 600;

			let width = img.width;
			let height = img.height;

			if (width > maxWidth) {
				const scaleFactor = maxWidth / width;
				width = maxWidth;
				height = height * scaleFactor;
			}

			if (height > maxHeight) {
				const scaleFactor = maxHeight / height;
				height = maxHeight;
				width = width * scaleFactor;
			}

			// Resize canvas to image dimensions
			canvas.setWidth(width);
			canvas.setHeight(height);
			canvas.setBackgroundImage(img, canvas.renderAll.bind(canvas), {
				scaleX: width / img.width,
				scaleY: height / img.height,
				originX: 'center',
				originY: 'center',
				left: width / 2,
				top: height / 2
			});

			// Center canvas in container
			canvasWrapper.style.textAlign = 'center';
			canvas.wrapperEl.style.margin = '0 auto';

			// Hide drop area and show canvas
			dropArea.style.display = 'none';
			canvasWrapper.style.display = 'block';

			// Enable buttons
			addTextButton.disabled = false;
			clearButton.disabled = false;

			// Ensure canvas is properly rendered
			canvas.renderAll();
		});
	};

	reader.readAsDataURL(file);
}

// Add text to canvas
function addTextToCanvas() {
	const text = textInput.value.trim().toUpperCase();
	if (!text) return;

	const textObj = new fabric.Text(text, {
		left: canvas.width / 2,
		top: canvas.height / 2,
		fontFamily: 'Arial Black, Arial Bold, Gadget, sans-serif',
		fontSize: 64,
		fill: 'red',
		strokeWidth: 3,
		stroke: 'black',
		textAlign: 'center',
		originX: 'center',
		originY: 'center',
		fontWeight: 900
	});

	// Set controls to maintain aspect ratio
	textObj.setControlsVisibility({
		mt: false,
		mb: false,
		ml: false,
		mr: false,
		bl: true,
		br: true,
		tl: true,
		tr: true,
		mtr: false
	});

	canvas.add(textObj);
	canvas.setActiveObject(textObj);
	textInput.value = '';

}

// Clear canvas (remove all objects but keep background image)
function clearCanvas() {
	const objects = canvas.getObjects();
	objects.forEach(obj => {
		canvas.remove(obj);
	});

	canvas.renderAll();
}

// Reset canvas (restore original image and remove all objects)
function resetCanvas() {
	clearCanvas();

	if (originalImage) {
		const maxWidth = 800;
		const maxHeight = 600;

		let width = originalImage.width;
		let height = originalImage.height;

		if (width > maxWidth) {
			const scaleFactor = maxWidth / width;
			width = maxWidth;
			height = height * scaleFactor;
		}

		if (height > maxHeight) {
			const scaleFactor = maxHeight / height;
			height = maxHeight;
			width = width * scaleFactor;
		}

		canvas.setWidth(width);
		canvas.setHeight(height);
		canvas.setBackgroundImage(originalImage, canvas.renderAll.bind(canvas), {
			scaleX: width / originalImage.width,
			scaleY: height / originalImage.height,
			originX: 'center',
			originY: 'center',
			left: width / 2,
			top: height / 2
		});

		// Center canvas in container
		canvasWrapper.style.textAlign = 'center';
		canvas.wrapperEl.style.margin = '0 auto';

		// Ensure canvas is properly rendered
		canvas.renderAll();
	}
}


// Display rebus in the interface
function displayRebus(rebus) {
	const rebusID = document.getElementById('rebus-id');
	const primaLettura = document.getElementById('prima-lettura');
	const secondaLettura = document.getElementById('seconda-lettura');

	rebusID.textContent = rebus.id;
	primaLettura.innerHTML = '';
	secondaLettura.innerHTML = '';

	// Process prima lettura
	const primaLetturaCounts = rebus.prima_lettura_n;
	const primaLetturaParagraph = document.createElement('p');
	primaLetturaParagraph.textContent = rebus.prima_lettura + ' (' + primaLetturaCounts+ ')';
	primaLettura.appendChild(primaLetturaParagraph);

	// Process seconda lettura
	const secondaLetturaCounts = rebus.seconda_lettura_n;
	const secondaLetturaParagraph = document.createElement('p');
	secondaLetturaParagraph.textContent = rebus.seconda_lettura + ' (' + secondaLetturaCounts+ ')';
	secondaLettura.appendChild(secondaLetturaParagraph);


	// Display difficulty
	displayDifficulty(rebus.difficulty || 'medio');

	// Reset UI state
	resetUIState();
}

// Display difficulty
function displayDifficulty(difficulty) {
	let difficultyClass;
	let difficultyText;
	let difficultyIcon;

	switch(difficulty.toLowerCase()) {
		case '1':
			difficultyClass = 'difficulty-easy';
			difficultyText = 'Livello 1';
			difficultyIcon = 'fa-smile';
			break;
		case '2':
			difficultyClass = 'difficulty-medium';
			difficultyText = 'Livello 2';
			difficultyIcon = 'fa-meh';
			break;
		case '3':
			difficultyClass = 'difficulty-hard';
			difficultyText = 'Livello 3';
			difficultyIcon = 'fa-frown';
			break;
		default:
			difficultyClass = '';
			difficultyText = '?';
			difficultyIcon = 'fa-meh';
	}

	difficultyDisplay.className = 'difficulty-badge ' + difficultyClass;
	difficultyDisplay.innerHTML = `<i class="fas ${difficultyIcon}"></i> ${difficultyText}`;
}

// Load next rebus from dataset
function loadRebus() {
	spinner.style.display = 'block';

	let url = `api/get_rebus.php?`;

	// Get URL parameters
	const urlParams = new URLSearchParams(window.location.search);

	// Check if a specific rebus ID is requested
	const timestamp = new Date().getTime(); // Add a timestamp to prevent caching
	if (urlParams.has('rebus-id')) {
		url += `&rebus-id=${urlParams.get('rebus-id')}&timestamp=${timestamp}`;
	} else {
		window.location.href = `index.php`;
	}

	// Fetch next rebus from PHP backend
	fetch(url)
		.then(response => {
			if (!response.ok) {
				const error = new Error(`Server responded with status: ${response.status}`);
				error.status = response.status; // Add the status code to the error object
				throw error
			}
			return response.json();
		})
		.then(data => {
			spinner.style.display = 'none';

			// Check if the rebus is already annotated
			if (data.annotated === true) {
				showNotification('Questo rebus è già stato annotato.', 'warning');
				displayErrorPage( true, false);
				return;
			}

			// Everything is fine, display the rebus
			currentRebus = data;
			displayRebus(currentRebus);

		})
		.catch(error => {
			spinner.style.display = 'none';

			// Handle error based on status code
			if(error.status === 404) {
				displayErrorPage(false, true);
				showNotification('Questo rebus non esiste.', 'info');
			} else {
				displayErrorPage(false, false);
				showNotification(`Errore API: ${error.message}`, 'warning');
			}
		});
}

// Display message for already annotated rebus
function displayErrorPage(already_annotated, not_found) {
	// Get main container
	const container = document.querySelector('.container');

	// Clear all content
	container.innerHTML = '';

	// Create message element
	const messageDiv = document.createElement('div');
	messageDiv.style.textAlign = 'center';
	messageDiv.style.padding = '50px 20px';
	messageDiv.style.fontSize = '24px';
	messageDiv.style.color = '#e0e0e0';
	if(already_annotated) {
		messageDiv.innerHTML = '<p>Questo rebus è già stato annotato.</p>';
	}
	else if(not_found) {
		messageDiv.innerHTML = '<p>Questo rebus non esiste.</p>';
	} else {
		messageDiv.innerHTML = '<p>Errore sconosciuto.</p>';
	}


	// Create refresh button
	const refreshButton = document.createElement('button');
	refreshButton.textContent = 'Torna alla lista dei rebus';
	refreshButton.style.marginTop = '30px';
	refreshButton.style.padding = '12px 25px';
	refreshButton.style.fontSize = '18px';
	refreshButton.onclick = function() {
		window.location.href = `index.php`;
	};

	// Append elements to container
	messageDiv.appendChild(refreshButton);
	container.appendChild(messageDiv);

	// Set currentRebus to empty object
	currentRebus = {};
}

// Reset UI state
function resetUIState() {
	// Reset canvas
	canvas.clear();
	canvas.setWidth(800);
	canvas.setHeight(400);
	canvas.setBackgroundColor('#262626', canvas.renderAll.bind(canvas));

	// Show drop area and hide canvas
	dropArea.style.display = 'flex';
	canvasWrapper.style.display = 'none';

	// Disable buttons
	addTextButton.disabled = true;
	clearButton.disabled = true;

	// Reset original image
	originalImage = null;
}



// Redirect to index page
function redirectToIndex() {
	window.location.href = 'index.php';
}

// Submit annotation
function submitAnnotation() {

	if (!currentRebus || !originalImage) {
		showNotification("Devi aggiungere una immagine!", "warning");
		return;
	}

	// Show loading spinner
	spinner.style.display = 'block';

	// Convert canvas to image data URL
	const imageDataURL = canvas.toDataURL({format: 'png'});

	// Prepare data for submission
	const data = {
		rebus_id: currentRebus.id,
		image_data: imageDataURL
	};


	// Submit to PHP backend
	fetch(`api/submit_annotation.php`, {
		method: 'POST',
		headers: {
			'Content-Type': 'application/json'
		},
		body: JSON.stringify(data)
	})
		.then(response => response.json())
		.then(data => {
			spinner.style.display = 'none';
			if (data.success) {
				showNotification('Annotazione inviata con successo!', 'success');
				// Redirect to index page after successful annotation
				setTimeout(redirectToIndex, 1500);
			} else {
				showNotification(data.message || 'Invio dell\'annotazione fallito', 'error');
			}
		})
		.catch(error => {
			spinner.style.display = 'none';
			console.error('Error submitting annotation:', error);
			showNotification('Failed to submit annotation. Please try again.', 'error');
		});
}

// Show notification with type (success, error, warning, info)
function showNotification(message, type = 'success') {
	notification.textContent = message;
	notification.className = 'notification'; // Reset classes

	// Add type-specific styling
	switch (type) {
		case 'error':
			notification.style.backgroundColor = '#cf6679';
			break;
		case 'warning':
			notification.style.backgroundColor = '#ffb74d';
			break;
		case 'info':
			notification.style.backgroundColor = '#64b5f6';
			break;
		case 'success':
		default:
			notification.style.backgroundColor = '#03dac6';
			break;
	}

	notification.classList.add('show');

	setTimeout(() => {
		notification.classList.remove('show');
	}, 3000);
}



// Initialize the app when the DOM is loaded
document.addEventListener('DOMContentLoaded', init);

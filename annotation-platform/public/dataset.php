<?php
require __DIR__ . '/../config.php';
?>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Sostituisci Dataset - Open Rebus</title>
    <link rel="stylesheet" href="styles.css">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css">
    <script src="https://cdnjs.cloudflare.com/ajax/libs/PapaParse/5.3.0/papaparse.min.js"></script>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>Open Rebus - Sostituisci Dataset</h1>
            <button class="back-button" onclick="window.location.href = 'index.php'"><i class="fas fa-arrow-left"></i> Torna alla Lista</button>
        </div>

        <div class="dataset-container">
            <h2><i class="fas fa-database"></i> Carica Nuovo Dataset</h2>
            <p>Carica un file TSV per estendere o sostituire il dataset corrente. Colonne richieste: id, prima_lettura, seconda_lettura, difficulty (1–3).</p>
            <p>Estendere il dataset aggiunge nuovi rebus con id diverso da quelli già presenti.</p>

            <div class="tsv-drop-area" id="tsv-drop-area">
                <h3>Trascina qui il file TSV</h3>
                <p>oppure</p>
                <input type="file" id="file-input" class="file-input" accept=".tsv">
                <button class="browse-button" id="browse-button">Sfoglia file</button>
            </div>

            <div class="file-info" id="file-info">
                <p><strong>Nome file:</strong> <span id="file-name"></span></p>
                <p><strong>Dimensione:</strong> <span id="file-size"></span></p>
                <span id="file-details"></span>
            </div>

            <div class="upload-status processing" id="processing-status">
                <div class="spinner"></div>
                <span>Elaborazione in corso...</span>
            </div>

            <div class="upload-status success" id="success-status">
                <i class="fas fa-check-circle"></i> Il dataset è stato aggiornato con successo!
            </div>

            <div class="upload-status error" id="error-status">
                <i class="fas fa-exclamation-triangle"></i> <span id="error-message">Si è verificato un errore durante l'aggiornamento del dataset.</span>
            </div>

            <div class="action-buttons">
                <button class="submit-button" id="upload-extend-button" disabled><i class="fas fa-upload"></i> Estendi Dataset</button>
                <button class="submit-button" id="upload-replace-button" disabled><i class="fas fa-upload"></i> Rimpiazza Dataset</button>
            </div>
        </div>
    </div>

    <script>

        let TSV_FILE_CONTENT = null;

        // Get DOM elements
        const dropArea = document.getElementById('tsv-drop-area');
        const fileInput = document.getElementById('file-input');
        const browseButton = document.getElementById('browse-button');
        const uploadExtendButton = document.getElementById('upload-extend-button');
        const uploadReplaceButton = document.getElementById('upload-replace-button');
        const fileInfo = document.getElementById('file-info');
        const fileName = document.getElementById('file-name');
        const fileSize = document.getElementById('file-size');
        const fileDetails = document.getElementById('file-details');
        const processingStatus = document.getElementById('processing-status');
        const successStatus = document.getElementById('success-status');
        const errorStatus = document.getElementById('error-status');
        const errorMessage = document.getElementById('error-message');

        // Hide status messages initially
        processingStatus.style.display = 'none';
        successStatus.style.display = 'none';
        errorStatus.style.display = 'none';

        // Event listeners for drag and drop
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

        // Handle dropped file
        dropArea.addEventListener('drop', handleDrop, false);

        function handleDrop(e) {
            const dt = e.dataTransfer;
            const files = dt.files;

            if (files.length > 0) {
                handleFiles(files);
            }
        }

        // Open file dialog when browse button is clicked
        browseButton.addEventListener('click', () => {
            fileInput.click();
        });

        // Handle selected file
        fileInput.addEventListener('change', () => {
            if (fileInput.files.length > 0) {
                handleFiles(fileInput.files);
            }
        });

        function handleFiles(files) {
            TSV_FILE_CONTENT = null;
            uploadExtendButton.disabled = uploadReplaceButton.disabled = true;
            errorStatus.style.display = 'none';
            const file = files[0];

            // Check if file is TSV
            if (file.name.toLowerCase().endsWith('.tsv')) {
                // Display file info
                fileName.textContent = file.name;
                fileSize.textContent = formatFileSize(file.size);
                fileInfo.style.display = 'block';

                // Read the file content
                const reader = new FileReader();
                reader.onload = function(e) {
                    const tsvContent = e.target.result;

                    try {
                        TSV_FILE_CONTENT = processTSV(tsvContent);
                        uploadExtendButton.disabled = uploadReplaceButton.disabled = false;
                    } catch (error) {
                        fileDetails.textContent = error.message;
                        return;
                    }

                    // add some info in the info section by adding it
                    fileDetails.innerHTML = `<p><br></p>`;
                    fileDetails.innerHTML += `<p><strong>Rebus da importare:</strong> ${TSV_FILE_CONTENT.length.toLocaleString()}</p>`;

                    // count the amount of elements with different difficulty values and print each of them in a line in the file info
                    const difficultyCounts = TSV_FILE_CONTENT.reduce((acc, item) => {
                        const difficulty = item.difficulty;
                        if (difficulty) {
                            acc[difficulty] = (acc[difficulty] || 0) + 1;
                        }
                        return acc;
                    }, {});

                    //for each key in difficulty counts print the value
                    for (const [key, value] of Object.entries(difficultyCounts)) {
                        fileDetails.innerHTML += `<p><strong>Rebus di difficoltà ${key}:</strong> ${value.toLocaleString()}</p>`;
                    }

                };
                reader.readAsText(file);

            } else {
                // Show error for non-TSV files
                errorMessage.textContent = 'È possibile caricare solo file TSV.';
                errorStatus.style.display = 'block';
                setTimeout(() => {
                    errorStatus.style.display = 'none';
                }, 3000);
            }
        }

        function formatFileSize(bytes) {
            if (bytes < 1024) {
                return bytes + ' bytes';
            } else if (bytes < 1048576) {
                return (bytes / 1024).toFixed(2) + ' KB';
            } else {
                return (bytes / 1048576).toFixed(2) + ' MB';
            }
        }

        // Handle upload button click
        uploadExtendButton.addEventListener('click', () => sendToServer('extend'));
        uploadReplaceButton.addEventListener('click', () => sendToServer('replace'));

        //action can either be extend or replace, server side will manage that
        function sendToServer(action) {

            if (!TSV_FILE_CONTENT) {
                errorMessage.textContent = 'Nessun file TSV selezionato.';
                errorStatus.style.display = 'block';
                return;
            }

            fetch('api/edit_dataset.php', {
                method: 'POST',
                body: JSON.stringify({
                    dataset: TSV_FILE_CONTENT,  // This would be the result of your TSV processing
                    action: action
                }),
                headers: {
                    'Content-Type': 'application/json'
                }
            })
            .then(response => response.json())
            .then(result => {
                processingStatus.style.display = 'none';
                if (result.success) {
                    successStatus.style.display = 'block';
                    setTimeout(() => {
                        window.location.href = 'index.php';
                    }, 2000);
                } else {
                    errorMessage.textContent = result.message || 'Errore durante il caricamento del file.';
                    errorStatus.style.display = 'block';
                    uploadExtendButton.disabled = false;
                    uploadReplaceButton.disabled = false;
                }
            })
            .catch(error => {
                processingStatus.style.display = 'none';
                errorMessage.textContent = 'Errore di connessione al server.';
                errorStatus.style.display = 'block';
                uploadExtendButton.disabled = false;
                uploadReplaceButton.disabled = false;
                console.error('Error:', error);
            });

        }


        // Function to convert words to their letter count, preserving symbols in their exact position
        function countLettersInPhrase(phrase) {
            if (!phrase) return '';

            // Replace dashes with spaces
            const cleanedPhrase = phrase.replace(/-/g, ' ');

            // Split by spaces
            const words = cleanedPhrase.split(' ').filter(word => word.length > 0);

            // Convert each word to a number representation, keeping special characters
            const counts = words.map(word => {
                let result = '';
                let letterCount = 0;

                for (let i = 0; i < word.length; i++) {
                    const char = word[i];
                    // If it's a letter or accented character
                    if (/[a-zA-ZÀ-ÿ]/.test(char)) {
                        letterCount++;
                    } else {
                        // If we have counted letters before this symbol, add the count
                        if (letterCount > 0) {
                            result += letterCount;
                            letterCount = 0;
                        }
                        // Keep the symbol as is
                        result += char;
                    }
                }

                // Add any remaining letter count
                if (letterCount > 0) {
                    result += letterCount;
                }

                return result;
            });

            // Join with spaces
            return counts.join(' ');
        }

        function processTSV(text) {
            const parsed = Papa.parse(text.trim(), {
                header: true, delimiter: '\t', skipEmptyLines: 'greedy',
                transformHeader: name => name.trim(), transform: value => value.trim()
            });
            if (parsed.errors.length || !parsed.data.length) {
                throw new Error('File TSV vuoto o non valido.');
            }
            const ids = new Set();
            return parsed.data.map((row, i) => {
                const {id, prima_lettura, seconda_lettura, difficulty} = row;
                if (!id || !/^[\w-]+$/.test(id) || ids.has(id) || !prima_lettura ||
                    !seconda_lettura || !/^[123]$/.test(difficulty)) {
                    throw new Error('Controlla intestazioni, ID univoci e dati alla riga ' + (i + 2));
                }
                ids.add(id);
                const item = {
                    id, prima_lettura, seconda_lettura, difficulty,
                    prima_lettura_n: row.prima_lettura_n || countLettersInPhrase(prima_lettura),
                    seconda_lettura_n: row.seconda_lettura_n || countLettersInPhrase(seconda_lettura)
                };
                for (const flag of ['Parole Specifiche', 'Leggere', 'Azioni', 'Caratteristiche']) {
                    if (flag in row) {
                        if (!/^(true|false|1|0)$/i.test(row[flag])) {
                            throw new Error('Valore non valido per ' + flag + ' alla riga ' + (i + 2));
                        }
                        item[flag] = /^(true|1)$/i.test(row[flag]);
                    }
                }
                return item;
            });
        }
    </script>
</body>
</html>

<?php
require __DIR__ . '/../config.php';
?>
<!DOCTYPE html>
<html lang="en">
<head>
	<meta charset="UTF-8">
	<meta name="viewport" content="width=device-width, initial-scale=1.0">
	<title>Rebus Annotation Tool</title>
	<link rel="stylesheet" href="styles.css">
	<script src="https://cdnjs.cloudflare.com/ajax/libs/fabric.js/5.3.1/fabric.min.js"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css">
</head>
<body>
	<h1>Annota Rebus</h1>


    <div class="container">

        <div class="top-buttons-container">
            <div class="rebus-id-container">
               <span id="rebus-id"></span>
            </div>
            <div class="submit-buttons">
                <button class="back-button" onclick="window.location.href = 'index.php'"><i class="fas fa-arrow-left"></i> Torna alla Lista</button>
            </div>
        </div>


        <div class="readings">
			<div class="reading-container">
				<div class="reading-title">Prima Lettura</div>
				<div id="prima-lettura" class="reading-display lettura-font"></div>
			</div>

			<div class="reading-container">
				<div class="reading-title">Seconda Lettura</div>
				<div id="seconda-lettura" class="reading-display lettura-font"></div>
			</div>
		</div>

		<div class="canvas-container">
			<div class="canvas-tools">
                <label for="text-input"></label><input type="text" id="text-input" placeholder="Inserisci testo">
				<button id="add-text-button" disabled>Aggiungi Testo</button>
				<button id="clear-button" disabled>Pulisci Canvas</button>
			</div>

			<div id="drop-area">
				<p>Trascina un'immagine qui</p>
				<p>oppure incolla un'immagine (Ctrl+V/Cmd+V)</p>
				<p>oppure</p>
				<p><button id="upload-button">Carica Immagine</button></p>
				<input type="file" id="file-input" accept="image/*" style="display: none;">
				<div class="spinner" id="loading-spinner"></div>
			</div>

			<div id="canvas-wrapper">
				<canvas id="drawing-canvas"></canvas>
			</div>
		</div>

		<div class="difficulty-container">
			<div class="difficulty-rating">
				<div id="difficulty-display" class="difficulty-badge">
					<!-- Difficulty will be displayed here -->
				</div>
			</div>

			<div class="submit-buttons">
				<button id="submit-button" class="submit-button" title="Seleziona un'immagine per abilitare">Invia Annotazione</button>
			</div>
		</div>
	</div>

	<div class="notification" id="notification">Annotazione inviata con successo!</div>

	<script src="script.js"></script>
</body>
</html>

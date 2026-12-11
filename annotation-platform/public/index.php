<?php
require __DIR__ . '/../config.php';
$dataset = read_dataset();
$total_rebuses = count($dataset['rebuses']);
$annotated_rebuses = count(array_filter($dataset['rebuses'], fn($row) => $row['annotated']));
$missing_annotations = $total_rebuses - $annotated_rebuses;
?>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Open Rebus</title>
    <link rel="stylesheet" href="styles.css">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css">
</head>
<body>
    <!-- Stats Topbar -->
    <div class="stats-topbar">
        <div class="stat-item">
            <span class="stat-value"><?php echo $total_rebuses; ?></span>
            <span class="stat-label">Totale</span>
        </div>
        <div class="stat-item">
            <span class="stat-value"><?php echo $annotated_rebuses; ?></span>
            <span class="stat-label">Annotati</span>
        </div>
        <div class="stat-item">
            <span class="stat-value"><?php echo $missing_annotations; ?></span>
            <span class="stat-label">Mancanti</span>
        </div>

        <button href="logout.php" class="logout-button" onclick="window.location.href = 'logout.php'">
            <i class="fas fa-sign-out-alt"></i> Logout
        </button>
    </div>

    <div class="container">
        <div class="header">
            <div class="header-left">
                <h1>Open Rebus - Lista</h1>
            </div>
            <div class="header-right">
                <button  onclick="window.location.href = 'api/download_zip.php'"><i class="fas fa-database"></i> Scarica Dataset</button>
                <button id="dataset-button" onclick="window.location.href = 'dataset.php'"><i class="fas fa-database"></i> Modifica Dataset</button>
            </div>
        </div>

        <!-- Add filters section -->
        <div class="filters-container">
            <div class="filter-group">
                <label for="annotation-filter">Stato:</label>
                <select id="annotation-filter" class="filter-select">
                    <option value="all" selected>Tutti</option>
                    <option value="annotated">Annotati</option>
                    <option value="not-annotated">Non Annotati</option>
                </select>
            </div>
            <div class="filter-group">
                <label for="difficulty-filter">Difficoltà:</label>
                <select id="difficulty-filter" class="filter-select">
                    <option value="all" selected>Tutti</option>
                    <option value="difficulty-easy">Livello 1</option>
                    <option value="difficulty-medium">Livello 2</option>
                    <option value="difficulty-hard">Livello 3</option>
                </select>
            </div>
            <button id="reset-filters" class="filter-button">
                <i class="fas fa-sync-alt"></i> Reset Filtri
            </button>
        </div>

        <div class="table-responsive">
            <table class="rebus-table">
                <thead>
                    <tr>
                        <th class="status-column"></th>
                        <th class="id-column">ID</th>
                        <th>Prima Lettura</th>
                        <th>Seconda Lettura</th>
                        <th class="status-column">Difficoltà</th>
                        <th class="status-column">Annotato</th>
                    </tr>
                </thead>
                <tbody>
                    <?php foreach ($dataset['rebuses'] as $rebus): ?>
                    <tr>
                            <td class="action-column">
                            <?php if (isset($rebus['annotated']) && $rebus['annotated']): ?>
                                <button class="action-button show-button" onclick="showRebusDetails('<?php echo htmlspecialchars($rebus['id']); ?>')">
                                    <i class="fas fa-eye"></i>
                                </button>
                            <?php else: ?>
                                <button class="action-button annotate-button" onclick="window.location.href='annotate.php?rebus-id=<?php echo urlencode($rebus['id']); ?>'">
                                   <i class="fas fa-edit"></i>
                                </button>
                            <?php endif; ?>
                        </td>
                        <td class="id-column"><?php echo htmlspecialchars($rebus['id']); ?></td>
                        <td class="lettura-font"><?php echo htmlspecialchars($rebus['prima_lettura']); ?></td>
                        <td class="lettura-font"><?php echo htmlspecialchars($rebus['seconda_lettura']); ?></td>


                        <td class="status-column">
                            <?php if (isset($rebus['difficulty']) && $rebus['difficulty']): ?>
                                <?php
                                    $difficultyClass = '';
                                    $difficultyIcon = '';

                                    switch($rebus['difficulty']) {
                                        case '1':
                                            $difficultyClass = 'difficulty-easy';
                                            $difficultyIcon = 'fa-smile';
                                            break;
                                        case '2':
                                            $difficultyClass = 'difficulty-medium';
                                            $difficultyIcon = 'fa-meh';
                                            break;
                                        case '3':
                                            $difficultyClass = 'difficulty-hard';
                                            $difficultyIcon = 'fa-frown';
                                            break;
                                        default:
                                            $difficultyClass = '';
                                            $difficultyIcon = 'fa-question-circle';
                                    }
                                ?>
                                <span class="status-icon <?php echo $difficultyClass; ?>" title="<?php echo ucfirst($rebus['difficulty']); ?>">
                                    <i class="fas <?php echo $difficultyIcon; ?>"></i>
                                </span>
                            <?php else: ?>
                                <span class="status-icon" title="Difficoltà non specificata">-</span>
                            <?php endif; ?>
                        </td>
                        <td class="status-column">
                            <?php if (isset($rebus['annotated']) && $rebus['annotated']): ?>
                                <span class="status-icon annotated" title="Annotato"><i class="fas fa-check-circle"></i></span>
                            <?php else: ?>
                                <span class="status-icon not-annotated" title="Non annotato"><i class="fas fa-times-circle"></i></span>
                            <?php endif; ?>
                        </td>

                    </tr>
                    <?php endforeach; ?>
                </tbody>
            </table>
        </div>
    </div>

    <!-- Modal for displaying rebus details -->
    <div id="rebusModal" class="modal-overlay">
        <div class="modal">

            <div class="modal-body">
                <table class="rebus-info-table" style="width:100%">
                    <tr>
                        <td class="info-label" style="width:20%">ID:</td>
                        <td style="width:80%" id="modal-rebus-id"></td>
                    </tr>
                    <tr>
                        <td class="info-label" style="width:20%">Prima Lettura:</td>
                        <td style="width:80%"><span class="lettura-font" id="modal-prima-lettura"></span></td>
                    </tr>
                    <tr>
                        <td class="info-label" style="width:20%">Seconda Lettura:</td>
                        <td style="width:80%"><span class="lettura-font" id="modal-seconda-lettura"></span></td>
                    </tr>
                    <tr>
                        <td class="info-label" style="width:20%">Difficoltà:</td>
                        <td style="width:80%" id="modal-difficulty"></td>
                    </tr>
                    <tr>
                        <td class="info-label" style="width:20%">Autore:</td>
                        <td style="width:80%" id="modal-annotator"></td>
                    </tr>
                </table>
                <img id="modal-image" class="rebus-image" src="" alt="Immagine Rebus">
                <div id="confirmation-dialog" class="confirmation-dialog" style="display: none;">
                    <p>Sei sicuro di voler eliminare questa annotazione? Questa azione non può essere annullata.</p>
                    <div class="confirmation-buttons">
                        <button class="cancel-delete" onclick="cancelDelete()">Annulla</button>
                        <button class="confirm-delete" onclick="confirmDelete()">Elimina</button>
                    </div>
                </div>
            </div>
            <div class="modal-footer">
                <button class="delete-button" onclick="showDeleteConfirmation()">Elimina Annotazione</button>
                <button class="close-button" onclick="closeModal()">Chiudi</button>
            </div>
        </div>
    </div>

    <script>
        // Current rebus ID for delete operations
        let currentRebusId = '';

        // Show rebus details modal
        function showRebusDetails(rebusId) {
            currentRebusId = rebusId;

            // Show loading state
            document.getElementById('modal-rebus-id').textContent = 'Caricamento...';
            document.getElementById('modal-prima-lettura').textContent = '';
            document.getElementById('modal-seconda-lettura').textContent = '';
            document.getElementById('modal-difficulty').textContent = '';
            document.getElementById('modal-annotator').textContent = '';
            document.getElementById('modal-image').src = '';

            // Show modal
            document.getElementById('rebusModal').style.display = 'flex';

            // Fetch rebus details from server
            fetchRebusDetails(rebusId);
        }

        // Fetch rebus details from server
        function fetchRebusDetails(rebusId) {
            let timestamp = new Date().getTime();
            fetch(`api/get_rebus.php?rebus-id=${encodeURIComponent(rebusId)}&t=${timestamp}`)
                .then(response => {
                    if (!response.ok) {
                        const error = new Error(`Server responded with status: ${response.status}`);
                        error.status = response.status; // Add the status code to the error object
                        throw error
                    }
                    return response.json();
                })
                .then(data => {
                    let rebus = data;
                    // Update modal with rebus details
                    document.getElementById('modal-rebus-id').textContent = rebus.id;
                    document.getElementById('modal-prima-lettura').textContent = rebus.prima_lettura + " (" + rebus.prima_lettura_n + ")";
                    document.getElementById('modal-seconda-lettura').textContent = rebus.seconda_lettura + " (" + rebus.seconda_lettura_n + ")";
                    document.getElementById('modal-difficulty').textContent = rebus.difficulty || 'Non specificata';
                    document.getElementById('modal-annotator').textContent = rebus.annotator || 'Non specificato';
                    document.getElementById('modal-image').src = rebus.image;
                })
                .catch(error => {
                    console.error('Error fetching rebus details:', error);
                    alert('Error loading rebus details. Please try again.');
                    closeModal();
                });
        }

        // Close the modal
        function closeModal() {
            document.getElementById('rebusModal').style.display = 'none';
            document.getElementById('confirmation-dialog').style.display = 'none';
        }

        // Show delete confirmation dialog
        function showDeleteConfirmation() {
            document.getElementById('confirmation-dialog').style.display = 'block';
        }

        // Cancel delete operation
        function cancelDelete() {
            document.getElementById('confirmation-dialog').style.display = 'none';
        }

        // Confirm delete operation
        function confirmDelete() {
            if (!currentRebusId) {
                alert('No rebus selected for deletion');
                return;
            }


            // Create form data
            const formData = new FormData();
            formData.append('rebus_id', currentRebusId);

            // Send delete request
            fetch(`api/delete_rebus.php`, {
                method: 'POST',
                body: formData
            })
                .then(response => response.json())
                .then((data) => {
                    if (data.success) {
                        closeModal();
                        // Reload the page to refresh the list
                        location.reload();
                    } else {
                        alert('Error: ' + data.message);
                    }
                })
                .catch(error => {
                    console.error('Error:', error);
                    alert('Failed to delete annotation. Please try again.');
                });
        }

        // Close modal when clicking outside
        window.onclick = function(event) {
            if (event.target === document.getElementById('rebusModal')) {
                closeModal();
            }
        };

        function downloadJSON(url, filename) {
            const a = document.createElement('a');
            a.href = url;
            a.download = filename;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
        }


        // ###################### TABLE FILTERS ######################

        // Save current filters to localStorage
        function saveFilters() {
            const annotationFilter = document.getElementById('annotation-filter');
            const difficultyFilter = document.getElementById('difficulty-filter');
            if (!annotationFilter || !difficultyFilter) return;
            localStorage.setItem('rebusFilters', JSON.stringify({
                annotation: annotationFilter.value,
                difficulty: difficultyFilter.value
            }));
        }

        function initTableFilters() {
            const annotationFilter = document.getElementById('annotation-filter');
            const difficultyFilter = document.getElementById('difficulty-filter');
            const resetFiltersButton = document.getElementById('reset-filters');

            if (!annotationFilter || !difficultyFilter) return; // Not on the index page

            // Load saved filters from localStorage
            const saved = JSON.parse(localStorage.getItem('rebusFilters') || '{}');
            if (saved.annotation) annotationFilter.value = saved.annotation;
            if (saved.difficulty) difficultyFilter.value = saved.difficulty;

            // Add event listeners to filters (save + apply)
            annotationFilter.addEventListener('change', () => { saveFilters(); applyFilters(); });
            difficultyFilter.addEventListener('change', () => { saveFilters(); applyFilters(); });
            resetFiltersButton.addEventListener('click', resetFilters);

            // Initial filtering (in case page loads with non-default filter values)
            applyFilters();
        }

        // Apply all filters to the table
        function applyFilters() {
            const annotationFilter = document.getElementById('annotation-filter');
            const difficultyFilter = document.getElementById('difficulty-filter');

            if (!annotationFilter || !difficultyFilter) return;

            const annotationValue = annotationFilter.value;
            const difficultyValue = difficultyFilter.value;

            const tableRows = document.querySelectorAll('.rebus-table tbody tr');

            tableRows.forEach(row => {
                let showRow = true;

                // Apply annotation filter
                if (annotationValue !== 'all') {
                    const isAnnotated = row.querySelector('.status-icon.annotated') !== null;
                    if ((annotationValue === 'annotated' && !isAnnotated) ||
                        (annotationValue === 'not-annotated' && isAnnotated)) {
                        showRow = false;
                    }
                }

                // Apply difficulty filter
                if (difficultyValue !== 'all' && showRow) {
                    const difficultyCell = row.querySelector('.difficulty-easy, .difficulty-medium, .difficulty-hard');

                    if (!difficultyCell || !difficultyCell.classList.contains(difficultyValue)) {
                        showRow = false;
                    }
                }

                // Show/hide the row
                row.style.display = showRow ? '' : 'none';
            });

        }

        // Reset all filters
        function resetFilters() {
            const annotationFilter = document.getElementById('annotation-filter');
            const difficultyFilter = document.getElementById('difficulty-filter');

            if (annotationFilter) annotationFilter.value = 'all';
            if (difficultyFilter) difficultyFilter.value = 'all';

            // Save reset state
            saveFilters();

            // Show all rows
            const tableRows = document.querySelectorAll('.rebus-table tbody tr');
            tableRows.forEach(row => {
                row.style.display = '';
            });

        }

        // Initialize table filters
        document.addEventListener('DOMContentLoaded', function() {
            initTableFilters();
        });

    </script>
</body>
</html>

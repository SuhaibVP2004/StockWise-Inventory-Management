// ===========================================================
// StockWise front-end behaviour
// File: inventory/static/inventory/js/script.js
// ===========================================================

document.addEventListener('DOMContentLoaded', function () {

    // ---------------------------------------------------------
    // 0. Stock bars: set each bar's width from its data-width value
    //    (the CSS starts bars at 0, so they animate to full width)
    // ---------------------------------------------------------
    var bars = document.querySelectorAll('[data-width]');
    requestAnimationFrame(function () {
        requestAnimationFrame(function () {
            bars.forEach(function (bar) {
                bar.style.width = bar.dataset.width + '%';
            });
        });
    });

    // ---------------------------------------------------------
    // 1. Mobile sidebar: open and close
    // ---------------------------------------------------------
    var sidebar = document.getElementById('sidebar');
    var backdrop = document.getElementById('backdrop');
    var toggle = document.getElementById('menuToggle');

    function setMenu(open) {
        if (!sidebar || !backdrop) return;
        sidebar.classList.toggle('open', open);
        backdrop.classList.toggle('show', open);
    }

    if (toggle) {
        toggle.addEventListener('click', function () { setMenu(true); });
    }
    if (backdrop) {
        backdrop.addEventListener('click', function () { setMenu(false); });
    }

    // Close the menu with the Escape key
    document.addEventListener('keydown', function (event) {
        if (event.key === 'Escape') setMenu(false);
    });

    // ---------------------------------------------------------
    // 2. Flash messages close by themselves after 5 seconds
    // ---------------------------------------------------------
    document.querySelectorAll('.flash').forEach(function (alertBox) {
        setTimeout(function () {
            bootstrap.Alert.getOrCreateInstance(alertBox).close();
        }, 5000);
    });

    // ---------------------------------------------------------
    // 3. Product delete modal: fill in the product name and form action
    // ---------------------------------------------------------
    document.querySelectorAll('.js-delete').forEach(function (btn) {
        btn.addEventListener('click', function () {
            document.getElementById('deleteName').textContent = btn.dataset.name;
            document.getElementById('deleteForm').action = btn.dataset.action;
        });
    });

    // ---------------------------------------------------------
    // 4. Category rename modal
    // ---------------------------------------------------------
    document.querySelectorAll('.js-edit-cat').forEach(function (btn) {
        btn.addEventListener('click', function () {
            document.getElementById('editName').value = btn.dataset.name;
            document.getElementById('editForm').action = btn.dataset.action;
        });
    });

    var editModal = document.getElementById('editModal');
    if (editModal) {
        editModal.addEventListener('shown.bs.modal', function () {
            var input = document.getElementById('editName');
            input.focus();
            input.select();
        });
    }

    // ---------------------------------------------------------
    // 5. Category delete modal: warn when the category still has products
    // ---------------------------------------------------------
    document.querySelectorAll('.js-delete-cat').forEach(function (btn) {
        btn.addEventListener('click', function () {
            var count = parseInt(btn.dataset.count, 10);
            var warning = document.getElementById('deleteCatWarning');

            document.getElementById('deleteCatName').textContent = btn.dataset.name;
            document.getElementById('deleteCatForm').action = btn.dataset.action;

            if (count > 0) {
                warning.textContent = 'This category has ' + count + ' product' + (count === 1 ? '' : 's') +
                    '. Deleting it will delete ' + (count === 1 ? 'that product' : 'those products') + ' too.';
                warning.classList.remove('d-none');
            } else {
                warning.classList.add('d-none');
            }
        });
    });

});
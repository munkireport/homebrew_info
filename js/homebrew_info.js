// Homebrew Info module formatters

// Core formatting functions for Boolean fields
// Format Boolean fields with success/danger classes: 1 = Yes (success), 0 = No (danger), NULL = Unknown (warning)
var formatHomebrewBoolean = function(col, row) {
    var cell = $('td:eq('+col+')', row),
        value = cell.text().trim();

    switch (value) {
        case '1':
            value = '<span class="label label-success">' + i18n.t('yes') + '</span>';
            break;
        case '0':
            value = '<span class="label label-danger">' + i18n.t('no') + '</span>';
            break;
        default:
            value = '<span class="label label-warning">' + i18n.t('unknown') + '</span>';
    }

    cell.html(value);
}

// Format text values with proper capitalization
var formatHomebrewText = function(col, row) {
    var cell = $('td:eq('+col+')', row),
        value = cell.text().trim();

    if (value && value !== '' && value !== 'null' && value !== 'NULL') {
        // Capitalize first letter of each word for better display
        value = value.replace(/\b\w/g, function(txt) {
            return txt.charAt(0).toUpperCase() + txt.substr(1).toLowerCase();
        });
        cell.text(value);
    } else {
        cell.text('');
    }
}

// Format Homebrew needs update (inverted logic - Yes = danger, No = success)
var formatHomebrewNeedsUpdate = function(col, row) {
    var cell = $('td:eq('+col+')', row),
        value = cell.text().trim();

    switch (value) {
        case '1':
            value = '<span class="label label-danger">' + i18n.t('yes') + '</span>';
            break;
        case '0':
            value = '<span class="label label-success">' + i18n.t('no') + '</span>';
            break;
        default:
            value = '<span class="label label-warning">' + i18n.t('unknown') + '</span>';
    }

    cell.html(value);
}

// Format outdated count with success/warning/danger based on count
var formatHomebrewOutdatedCount = function(col, row) {
    var cell = $('td:eq('+col+')', row),
        value = cell.text().trim();

    // Handle NULL, empty, or invalid values
    if (value === '' || value === 'null' || value === 'NULL' || isNaN(value)) {
        value = '<span class="label label-warning">' + i18n.t('unknown') + '</span>';
        cell.html(value);
        return;
    }

    var count = parseInt(value) || 0;
    var labelClass = 'label-success';
    var displayText = count.toString();

    if (count > 0) {
        labelClass = count <= 5 ? 'label-warning' : 'label-danger';
    }

    value = '<span class="label ' + labelClass + '">' + displayText + '</span>';
    cell.html(value);
}

// Filters
var homebrewNeedsUpdateFilter = function(colNumber, d){
    if(d.search.value == 'homebrew_needs_update_up_to_date') {
        // Match exactly '0' (up to date)
        d.columns[colNumber].search.value = '= 0';
        d.search.value = '';
    } else if(d.search.value == 'homebrew_needs_update_needs_update') {
        // Match exactly '1' (needs update)
        d.columns[colNumber].search.value = '= 1';
        d.search.value = '';
    }
}

var homebrewOutdatedPackagesFilter = function(colNumber, d){
    if(d.search.value == 'homebrew_outdated_packages_no') {
        // Match exactly '0' (no outdated packages)
        d.columns[colNumber].search.value = '= 0';
        d.search.value = '';
    } else if(d.search.value == 'homebrew_outdated_packages_yes') {
        // Match any number greater than 0 (has outdated packages)
        d.columns[colNumber].search.value = '> 0';
        d.search.value = '';
    }
}

// Make sure functions are in global scope
window.formatHomebrewBoolean = formatHomebrewBoolean;
window.formatHomebrewText = formatHomebrewText;
window.formatHomebrewNeedsUpdate = formatHomebrewNeedsUpdate;
window.formatHomebrewOutdatedCount = formatHomebrewOutdatedCount;
window.homebrewNeedsUpdateFilter = homebrewNeedsUpdateFilter;
window.homebrewOutdatedPackagesFilter = homebrewOutdatedPackagesFilter;

// Functions are defined and available
$(document).ready(function() {
    // Formatter functions are ready
});

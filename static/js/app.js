/**
 * SimpleWall JavaScript Application
 * Real-time firewall management interface
 */

document.addEventListener('DOMContentLoaded', function() {
    // Initialize tooltips
    initTooltips();
    
    // Initialize real-time updates
    initRealtimeUpdates();
    
    // Initialize form validations
    initFormValidations();
    
    // Initialize modals
    initModals();
    
    // Initialize tabs
    initTabs();
    
    // Initialize charts
    initCharts();
});

// Tooltips
function initTooltips() {
    const tooltips = document.querySelectorAll('[data-tooltip]');
    tooltips.forEach(element => {
        element.addEventListener('mouseenter', showTooltip);
        element.addEventListener('mouseleave', hideTooltip);
    });
}

function showTooltip(event) {
    const element = event.target;
    const tooltipText = element.getAttribute('data-tooltip');
    
    const tooltip = document.createElement('div');
    tooltip.className = 'tooltip';
    tooltip.textContent = tooltipText;
    tooltip.style.position = 'absolute';
    tooltip.style.background = '#333';
    tooltip.style.color = 'white';
    tooltip.style.padding = '5px 10px';
    tooltip.style.borderRadius = '4px';
    tooltip.style.fontSize = '12px';
    tooltip.style.zIndex = '1000';
    
    document.body.appendChild(tooltip);
    
    const rect = element.getBoundingClientRect();
    tooltip.style.left = rect.left + (rect.width / 2) - (tooltip.offsetWidth / 2) + 'px';
    tooltip.style.top = rect.top - tooltip.offsetHeight - 5 + 'px';
    
    element._tooltip = tooltip;
}

function hideTooltip(event) {
    const element = event.target;
    if (element._tooltip) {
        element._tooltip.remove();
        delete element._tooltip;
    }
}

// Real-time updates
function initRealtimeUpdates() {
    // Only initialize if we're on a page that needs real-time updates
    if (!document.querySelector('.realtime-badge')) {
        return;
    }
    
    // Connect to SSE endpoint
    const eventSource = new EventSource('/api/updates');
    
    eventSource.onmessage = function(event) {
        const data = JSON.parse(event.data);
        updateDashboard(data);
    };
    
    eventSource.onerror = function() {
        console.error('EventSource failed.');
        // Attempt to reconnect after 5 seconds
        setTimeout(initRealtimeUpdates, 5000);
    };
}

function updateDashboard(data) {
    // Update statistics
    if (data.blocked_ips) {
        updateStat('blocked-ips-count', data.blocked_ips);
    }
    if (data.blocked_domains) {
        updateStat('blocked-domains-count', data.blocked_domains);
    }
    if (data.active_rules) {
        updateStat('active-rules-count', data.active_rules);
    }
    
    // Update charts
    updateCharts(data);
    
    // Flash update indicator
    flashUpdateIndicator();
}

function updateStat(elementId, value) {
    const element = document.getElementById(elementId);
    if (element) {
        const oldValue = parseInt(element.textContent) || 0;
        if (oldValue !== value) {
            element.textContent = value;
            // Add animation
            element.classList.add('updated');
            setTimeout(() => element.classList.remove('updated'), 1000);
        }
    }
}

function flashUpdateIndicator() {
    const indicator = document.querySelector('.realtime-badge');
    if (indicator) {
        indicator.style.animation = 'none';
        setTimeout(() => {
            indicator.style.animation = 'pulse 2s infinite';
        }, 10);
    }
}

// Form validations
function initFormValidations() {
    const forms = document.querySelectorAll('form[data-validate]');
    forms.forEach(form => {
        form.addEventListener('submit', validateForm);
    });
    
    // IP address validation
    const ipInputs = document.querySelectorAll('input[data-validate-ip]');
    ipInputs.forEach(input => {
        input.addEventListener('blur', validateIpAddress);
    });
    
    // Domain validation
    const domainInputs = document.querySelectorAll('input[data-validate-domain]');
    domainInputs.forEach(input => {
        input.addEventListener('blur', validateDomain);
    });
}

function validateForm(event) {
    const form = event.target;
    let isValid = true;
    
    // Clear previous errors
    clearFormErrors(form);
    
    // Validate required fields
    const requiredFields = form.querySelectorAll('[required]');
    requiredFields.forEach(field => {
        if (!field.value.trim()) {
            showFieldError(field, 'This field is required');
            isValid = false;
        }
    });
    
    // Validate IP fields
    const ipFields = form.querySelectorAll('[data-validate-ip]');
    ipFields.forEach(field => {
        if (field.value && !validateIpAddress(field)) {
            isValid = false;
        }
    });
    
    // Validate domain fields
    const domainFields = form.querySelectorAll('[data-validate-domain]');
    domainFields.forEach(field => {
        if (field.value && !validateDomain(field)) {
            isValid = false;
        }
    });
    
    if (!isValid) {
        event.preventDefault();
        event.stopPropagation();
    }
    
    return isValid;
}

function validateIpAddress(input) {
    if (input.value === '') return true;
    
    const ipPattern = /^(25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.(25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.(25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.(25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)(\/([0-9]|[1-2][0-9]|3[0-2]))?$/;
    
    if (!ipPattern.test(input.value)) {
        showFieldError(input, 'Please enter a valid IP address (e.g., 192.168.1.1 or 192.168.1.0/24)');
        return false;
    }
    
    clearFieldError(input);
    return true;
}

function validateDomain(input) {
    if (input.value === '') return true;
    
    const domainPattern = /^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9][a-z0-9-]{0,61}[a-z0-9]$/i;
    
    if (!domainPattern.test(input.value)) {
        showFieldError(input, 'Please enter a valid domain name (e.g., example.com)');
        return false;
    }
    
    clearFieldError(input);
    return true;
}

function showFieldError(field, message) {
    const errorDiv = document.createElement('div');
    errorDiv.className = 'field-error';
    errorDiv.style.color = '#e74c3c';
    errorDiv.style.fontSize = '0.85rem';
    errorDiv.style.marginTop = '0.25rem';
    errorDiv.textContent = message;
    
    field.classList.add('error');
    field.parentNode.appendChild(errorDiv);
    
    field._errorDiv = errorDiv;
}

function clearFieldError(field) {
    if (field._errorDiv) {
        field._errorDiv.remove();
        delete field._errorDiv;
    }
    field.classList.remove('error');
}

function clearFormErrors(form) {
    const errorFields = form.querySelectorAll('.error');
    errorFields.forEach(field => {
        clearFieldError(field);
    });
}

// Modal system
function initModals() {
    // Open modal buttons
    const openModalButtons = document.querySelectorAll('[data-modal-open]');
    openModalButtons.forEach(button => {
        button.addEventListener('click', openModal);
    });
    
    // Close modal buttons
    const closeModalButtons = document.querySelectorAll('[data-modal-close]');
    closeModalButtons.forEach(button => {
        button.addEventListener('click', closeModal);
    });
    
    // Close modal on background click
    const modals = document.querySelectorAll('.modal');
    modals.forEach(modal => {
        modal.addEventListener('click', function(event) {
            if (event.target === this) {
                closeModal.call(this);
            }
        });
    });
    
    // Close modal on Escape key
    document.addEventListener('keydown', function(event) {
        if (event.key === 'Escape') {
            const openModal = document.querySelector('.modal.active');
            if (openModal) {
                closeModal.call(openModal);
            }
        }
    });
}

function openModal(event) {
    const modalId = event.target.getAttribute('data-modal-open');
    const modal = document.getElementById(modalId);
    if (modal) {
        modal.classList.add('active');
        document.body.style.overflow = 'hidden';
    }
}

function closeModal() {
    this.classList.remove('active');
    document.body.style.overflow = '';
}

// Tab system
function initTabs() {
    const tabContainers = document.querySelectorAll('.tabs');
    tabContainers.forEach(container => {
        const tabs = container.querySelectorAll('.tab');
        tabs.forEach(tab => {
            tab.addEventListener('click', switchTab);
        });
    });
}

function switchTab(event) {
    const tab = event.target;
    const tabContainer = tab.closest('.tabs-container') || tab.closest('.tabs').parentNode;
    const tabId = tab.getAttribute('data-tab');
    
    // Update active tab
    const tabs = tabContainer.querySelectorAll('.tab');
    tabs.forEach(t => t.classList.remove('active'));
    tab.classList.add('active');
    
    // Show active tab content
    const tabContents = tabContainer.querySelectorAll('.tab-content');
    tabContents.forEach(content => {
        content.classList.remove('active');
        if (content.getAttribute('data-tab-content') === tabId) {
            content.classList.add('active');
        }
    });
}

// Charts
function initCharts() {
    const chartElements = document.querySelectorAll('.chart');
    chartElements.forEach(element => {
        const chartType = element.getAttribute('data-chart-type') || 'line';
        const chartData = JSON.parse(element.getAttribute('data-chart-data') || '{}');
        
        if (chartType === 'line') {
            createLineChart(element, chartData);
        } else if (chartType === 'bar') {
            createBarChart(element, chartData);
        } else if (chartType === 'pie') {
            createPieChart(element, chartData);
        }
    });
    
    // Load traffic chart data
    loadTrafficChart();
}

function createLineChart(element, data) {
    // Simplified chart implementation
    // In production, use Chart.js or similar library
    const ctx = element.getContext ? element.getContext('2d') : null;
    if (!ctx) return;
    
    // Chart implementation would go here
}

function createBarChart(element, data) {
    // Bar chart implementation
}

function createPieChart(element, data) {
    // Pie chart implementation
}

function loadTrafficChart() {
    const trafficChart = document.getElementById('traffic-chart');
    if (!trafficChart) return;
    
    fetch('/api/traffic')
        .then(response => response.json())
        .then(data => {
            // Update chart with traffic data
            updateTrafficChart(data);
        })
        .catch(error => {
            console.error('Error loading traffic data:', error);
        });
}

function updateTrafficChart(data) {
    // Update chart implementation
}

function updateCharts(data) {
    // Update all charts with new data
    loadTrafficChart();
}

// API calls
class FirewallAPI {
    static async blockIP(ip, reason = '') {
        return this._callAPI('/api/block_ip', 'POST', { ip, reason });
    }
    
    static async unblockIP(ip) {
        return this._callAPI('/api/unblock_ip', 'POST', { ip });
    }
    
    static async blockDomain(domain, reason = '') {
        return this._callAPI('/api/block_domain', 'POST', { domain, reason });
    }
    
    static async unblockDomain(domain) {
        return this._callAPI('/api/unblock_domain', 'POST', { domain });
    }
    
    static async addRule(ruleData) {
        return this._callAPI('/api/add_rule', 'POST', ruleData);
    }
    
    static async deleteRule(ruleId) {
        return this._callAPI(`/api/delete_rule/${ruleId}`, 'DELETE');
    }
    
    static async getStats() {
        return this._callAPI('/api/stats', 'GET');
    }
    
    static async getStatus() {
        return this._callAPI('/api/status', 'GET');
    }
    
    static async createBackup() {
        return this._callAPI('/api/backup', 'POST');
    }
    
    static async _callAPI(endpoint, method, data = null) {
        const options = {
            method: method,
            headers: {
                'Content-Type': 'application/json',
                'X-CSRF-Token': document.querySelector('meta[name="csrf-token"]')?.content || ''
            }
        };
        
        if (data && (method === 'POST' || method === 'PUT')) {
            options.body = JSON.stringify(data);
        }
        
        try {
            const response = await fetch(endpoint, options);
            const result = await response.json();
            
            if (!response.ok) {
                throw new Error(result.error || 'API request failed');
            }
            
            return result;
        } catch (error) {
            console.error('API call failed:', error);
            throw error;
        }
    }
}

// Toast notifications
function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    
    toast.style.position = 'fixed';
    toast.style.bottom = '20px';
    toast.style.right = '20px';
    toast.style.padding = '1rem 1.5rem';
    toast.style.background = type === 'success' ? '#27ae60' : 
                            type === 'error' ? '#e74c3c' : 
                            type === 'warning' ? '#f39c12' : '#3498db';
    toast.style.color = 'white';
    toast.style.borderRadius = '4px';
    toast.style.boxShadow = '0 2px 10px rgba(0,0,0,0.2)';
    toast.style.zIndex = '10000';
    toast.style.animation = 'slideIn 0.3s ease';
    
    document.body.appendChild(toast);
    
    setTimeout(() => {
        toast.style.animation = 'slideOut 0.3s ease';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

// Confirmation dialogs
function confirmAction(message, callback) {
    const modal = document.createElement('div');
    modal.className = 'modal active';
    modal.innerHTML = `
        <div class="modal-content" style="max-width: 400px;">
            <div class="modal-header">
                <h3>Confirm Action</h3>
                <button class="modal-close" data-modal-close>&times;</button>
            </div>
            <div class="modal-body">
                <p>${message}</p>
            </div>
            <div class="modal-footer" style="display: flex; justify-content: flex-end; gap: 1rem; margin-top: 1.5rem;">
                <button class="btn" onclick="this.closest('.modal').remove()">Cancel</button>
                <button class="btn btn-danger" onclick="this.closest('.modal').remove(); callback()">Confirm</button>
            </div>
        </div>
    `;
    
    document.body.appendChild(modal);
    
    // Store callback in window object temporarily
    window.callback = callback;
}

// Export functions for global use
window.FirewallAPI = FirewallAPI;
window.showToast = showToast;
window.confirmAction = confirmAction;
window.validateIpAddress = validateIpAddress;
window.validateDomain = validateDomain;
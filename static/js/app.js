// Enhanced app.js for CropYield AI - FIXED VERSION
document.addEventListener('DOMContentLoaded', function() {
    
    // Navbar functionality
    const navToggler = document.querySelector('.navbar-toggler');
    const navMenu = document.querySelector('#navbarNav');
    
    if (navToggler && navMenu) {
        navToggler.addEventListener('click', function() {
            console.log('Nav toggler clicked');
        });
    }

    // Auto-dismiss flash messages
    const alerts = document.querySelectorAll('.alert');
    alerts.forEach(alert => {
        setTimeout(() => {
            if (alert.parentNode) {
                alert.style.transition = 'opacity 0.5s ease-out';
                alert.style.opacity = '0';
                setTimeout(() => {
                    if (alert.parentNode) {
                        alert.remove();
                    }
                }, 500);
            }
        }, 5000);
    });

    // Form validation enhancements
    const forms = document.querySelectorAll('form');
    forms.forEach(form => {
        // Remove the preventDefault that was blocking form submission
        form.addEventListener('submit', function(e) {
            const requiredFields = form.querySelectorAll('input[required], select[required]');
            let isValid = true;
            
            requiredFields.forEach(field => {
                if (!field.value.trim()) {
                    field.classList.add('is-invalid');
                    isValid = false;
                } else {
                    field.classList.remove('is-invalid');
                }
            });
            
            if (!isValid) {
                e.preventDefault();
                showAlert('Please fill in all required fields', 'warning');
                // Reset button state
                const submitButton = form.querySelector('button[type="submit"]');
                if (submitButton) {
                    submitButton.disabled = false;
                    submitButton.innerHTML = submitButton.getAttribute('data-original-text') || 'Submit';
                }
            }
        });
    });

    // Add loading states to buttons - FIXED
    const submitButtons = document.querySelectorAll('button[type="submit"]');
    submitButtons.forEach(button => {
        // Store original text
        button.setAttribute('data-original-text', button.innerHTML);
        
        const form = button.closest('form');
        if (form) {
            form.addEventListener('submit', function(e) {
                // Only show loading if form is valid
                const requiredFields = form.querySelectorAll('input[required], select[required]');
                let isValid = true;
                
                requiredFields.forEach(field => {
                    if (!field.value.trim()) {
                        isValid = false;
                    }
                });
                
                if (isValid) {
                    button.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Processing...';
                    button.disabled = true;
                }
            });
        }
    });

    // Number input validation
    const numberInputs = document.querySelectorAll('input[type="number"]');
    numberInputs.forEach(input => {
        input.addEventListener('input', function() {
            const value = parseFloat(input.value);
            const min = parseFloat(input.min);
            const max = parseFloat(input.max);
            
            if (input.value && (isNaN(value) || (min && value < min) || (max && value > max))) {
                input.classList.add('is-invalid');
                // Add helper text
                let helpText = input.nextElementSibling;
                if (!helpText || !helpText.classList.contains('invalid-feedback')) {
                    helpText = document.createElement('div');
                    helpText.className = 'invalid-feedback';
                    input.parentNode.appendChild(helpText);
                }
                helpText.textContent = `Please enter a value between ${min} and ${max}`;
                helpText.style.display = 'block';
            } else {
                input.classList.remove('is-invalid');
                const helpText = input.nextElementSibling;
                if (helpText && helpText.classList.contains('invalid-feedback')) {
                    helpText.style.display = 'none';
                }
            }
        });
    });

    // Smooth scrolling for internal links
    const internalLinks = document.querySelectorAll('a[href^="#"]');
    internalLinks.forEach(link => {
        link.addEventListener('click', function(e) {
            const targetId = link.getAttribute('href');
            if (targetId && targetId !== '#') {
                const targetElement = document.querySelector(targetId);
                if (targetElement) {
                    e.preventDefault();
                    targetElement.scrollIntoView({
                        behavior: 'smooth'
                    });
                }
            }
        });
    });

    // Add animation classes to elements when they come into view
    const observerOptions = {
        threshold: 0.1,
        rootMargin: '0px 0px -50px 0px'
    };

    const observer = new IntersectionObserver(function(entries) {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('animate-in');
            }
        });
    }, observerOptions);

    // Observe elements that should animate in
    const animateElements = document.querySelectorAll('.stat-card, .feature-card, .result-card');
    animateElements.forEach(el => {
        observer.observe(el);
    });

    // Enhanced form reset functionality
    const resetButtons = document.querySelectorAll('button[type="reset"]');
    resetButtons.forEach(button => {
        button.addEventListener('click', function(e) {
            const form = button.closest('form');
            if (form) {
                // Clear validation classes
                const invalidFields = form.querySelectorAll('.is-invalid');
                invalidFields.forEach(field => {
                    field.classList.remove('is-invalid');
                });
                
                // Reset submit button state
                const submitButton = form.querySelector('button[type="submit"]');
                if (submitButton) {
                    submitButton.disabled = false;
                    submitButton.innerHTML = submitButton.getAttribute('data-original-text') || 'Submit';
                }
                
                // Clear any result containers
                const resultContainer = document.querySelector('.result-container');
                if (resultContainer) {
                    resultContainer.style.display = 'none';
                }
                
                showAlert('Form has been reset', 'info');
            }
        });
    });

    // Add visual feedback for select elements
    const selectElements = document.querySelectorAll('select');
    selectElements.forEach(select => {
        select.addEventListener('change', function() {
            if (select.value) {
                select.classList.add('has-value');
            } else {
                select.classList.remove('has-value');
            }
        });
    });

    // Mobile optimization - viewport height fix for mobile browsers
    function setViewportHeight() {
        const vh = window.innerHeight * 0.01;
        document.documentElement.style.setProperty('--vh', `${vh}px`);
    }
    setViewportHeight();
    window.addEventListener('resize', setViewportHeight);

    // Touch feedback for mobile
    if ('ontouchstart' in window) {
        document.body.classList.add('touch-device');
        
        const touchElements = document.querySelectorAll('.btn, .card, .nav-link');
        touchElements.forEach(el => {
            el.addEventListener('touchstart', function() {
                el.classList.add('touch-active');
            });
            el.addEventListener('touchend', function() {
                setTimeout(() => {
                    el.classList.remove('touch-active');
                }, 100);
            });
        });
    }
});

// Utility function to show alerts dynamically
function showAlert(message, type = 'info') {
    const alertContainer = document.querySelector('.flash-container') || createAlertContainer();
    
    const alert = document.createElement('div');
    alert.className = `alert alert-${type} alert-dismissible fade show animate-in`;
    alert.setAttribute('role', 'alert');
    alert.innerHTML = `
        <i class="fas fa-${getAlertIcon(type)}"></i>
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
    `;
    
    alertContainer.appendChild(alert);
    
    // Auto dismiss
    setTimeout(() => {
        if (alert.parentNode) {
            alert.style.opacity = '0';
            setTimeout(() => {
                if (alert.parentNode) {
                    alert.remove();
                }
            }, 300);
        }
    }, 4000);
}

// Create alert container if it doesn't exist
function createAlertContainer() {
    const container = document.createElement('div');
    container.className = 'flash-container';
    document.body.insertBefore(container, document.body.firstChild);
    return container;
}

// Get appropriate icon for alert type
function getAlertIcon(type) {
    const icons = {
        'success': 'check-circle',
        'danger': 'exclamation-triangle',
        'warning': 'exclamation-triangle',
        'info': 'info-circle'
    };
    return icons[type] || 'info-circle';
}

// PWA installation prompt
let deferredPrompt;

window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault();
    deferredPrompt = e;
    
    // Only show install banner if not already installed
    if (!window.matchMedia('(display-mode: standalone)').matches) {
        // Show install button or banner
        const installBanner = document.createElement('div');
        installBanner.className = 'install-banner';
        installBanner.innerHTML = `
            <div class="container">
                <p><i class="fas fa-download"></i> Install CropYield AI for a better experience!</p>
                <button class="btn btn-primary btn-sm" onclick="installApp()">Install</button>
                <button class="btn btn-secondary btn-sm" onclick="dismissInstall()">Later</button>
            </div>
        `;
        
        // Add styles for install banner
        const style = document.createElement('style');
        style.textContent = `
            .install-banner {
                position: fixed;
                bottom: 20px;
                left: 20px;
                right: 20px;
                background: white;
                padding: 15px;
                border-radius: 10px;
                box-shadow: 0 4px 12px rgba(0,0,0,0.15);
                z-index: 1000;
                animation: slideUp 0.5s ease-out;
            }
            @keyframes slideUp {
                from { transform: translateY(100%); }
                to { transform: translateY(0); }
            }
            .install-banner .container {
                display: flex;
                justify-content: space-between;
                align-items: center;
                flex-wrap: wrap;
                gap: 10px;
            }
            @media (max-width: 576px) {
                .install-banner .container {
                    flex-direction: column;
                    text-align: center;
                }
            }
        `;
        document.head.appendChild(style);
        document.body.appendChild(installBanner);
    }
});

// Install PWA
function installApp() {
    if (deferredPrompt) {
        deferredPrompt.prompt();
        deferredPrompt.userChoice.then((choiceResult) => {
            if (choiceResult.outcome === 'accepted') {
                console.log('User accepted the install prompt');
                showAlert('App installed successfully!', 'success');
            }
            deferredPrompt = null;
            document.querySelector('.install-banner')?.remove();
        });
    }
}

// Dismiss install prompt
function dismissInstall() {
    document.querySelector('.install-banner')?.remove();
    // Store dismissal in localStorage to not show again immediately
    // Note: localStorage is not supported in Claude.ai artifacts
    try {
        localStorage.setItem('installDismissed', Date.now());
    } catch (e) {
        console.log('localStorage not available');
    }
}

// Error handling
window.addEventListener('error', function(e) {
    console.error('Application error:', e);
});

// Service Worker registration for PWA
if ('serviceWorker' in navigator) {
    window.addEventListener('load', () => {
        navigator.serviceWorker.register('/static/sw.js')
            .then(registration => console.log('ServiceWorker registered'))
            .catch(err => console.log('ServiceWorker registration failed'));
    });
}
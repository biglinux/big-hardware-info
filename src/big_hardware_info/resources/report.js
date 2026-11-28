// ScrollSpy to update Sidebar active state
document.addEventListener('DOMContentLoaded', () => {
    const scrollContainer = document.getElementById('contentScroll');
    const sections = document.querySelectorAll('.section-anchor');
    const navItems = document.querySelectorAll('.nav-item');

    function onScroll() {
        let current = '';

        sections.forEach(section => {
            const sectionTop = section.offsetTop;
            // Offset for header
            if (scrollContainer.scrollTop >= sectionTop - 100) {
                current = section.getAttribute('id');
            }
        });

        navItems.forEach(item => {
            item.classList.remove('active');
            if (item.dataset.target === current) {
                item.classList.add('active');
                // Ensure sidebar scrolls to active item
                item.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
            }
        });
    }

    scrollContainer.addEventListener('scroll', onScroll);
});

// Navigation
function scrollToSection(id) {
    const element = document.getElementById(id);
    if (element) {
        element.scrollIntoView({ behavior: 'smooth' });
    }
}

// Search - filters cards within sections and shows only matching items
function filterContent() {
    const input = document.getElementById('searchInput');
    const filter = input.value.trim().toUpperCase();
    const sections = document.querySelectorAll('.section-anchor');
    const navItems = document.querySelectorAll('.nav-item');

    // If empty, show all
    if (filter.length === 0) {
        sections.forEach(section => {
            section.style.display = "";
            section.classList.remove('search-match');
            // Show all cards
            const cards = section.querySelectorAll('.card');
            cards.forEach(card => card.style.display = "");
            // Close any opened details
            const details = section.querySelectorAll('details');
            details.forEach(d => d.removeAttribute('data-search-opened'));
        });
        navItems.forEach(nav => nav.style.display = "");
        return;
    }

    // Track which sections have matching cards
    const matchingSections = new Set();

    sections.forEach(section => {
        let sectionHasMatch = false;

        // Check section title
        const title = section.querySelector('h2');
        const titleText = title ? title.textContent.toUpperCase() : '';
        const titleMatch = titleText.indexOf(filter) > -1;

        if (titleMatch) {
            // Title matches - show entire section
            sectionHasMatch = true;
            const cards = section.querySelectorAll('.card');
            cards.forEach(card => card.style.display = "");
        } else {
            // Check each card individually
            const cards = section.querySelectorAll('.card');
            cards.forEach(card => {
                const cardText = card.textContent.toUpperCase();
                if (cardText.indexOf(filter) > -1) {
                    card.style.display = "";
                    sectionHasMatch = true;

                    // Expand details inside matching card
                    const cardDetails = card.querySelectorAll('details');
                    cardDetails.forEach(d => {
                        if (d.textContent.toUpperCase().indexOf(filter) > -1) {
                            d.open = true;
                            d.setAttribute('data-search-opened', 'true');
                        }
                    });
                } else {
                    card.style.display = "none";
                }
            });
        }

        // Also check spec-items and other content outside cards
        if (!sectionHasMatch) {
            const otherContent = section.querySelectorAll('.spec-item, .info-box, pre');
            otherContent.forEach(el => {
                if (el.textContent.toUpperCase().indexOf(filter) > -1) {
                    sectionHasMatch = true;
                }
            });
        }

        if (sectionHasMatch) {
            section.style.display = "";
            section.classList.add('search-match');
            matchingSections.add(section.id);
        } else {
            section.style.display = "none";
            section.classList.remove('search-match');
        }
    });

    // Also filter sidebar navigation to match visible sections
    navItems.forEach(nav => {
        const href = nav.getAttribute('href');
        if (href) {
            const sectionId = href.replace('#', '');
            const navText = nav.textContent.toUpperCase();
            if (matchingSections.has(sectionId) || navText.indexOf(filter) > -1) {
                nav.style.display = "";
            } else {
                nav.style.display = "none";
            }
        }
    });
}

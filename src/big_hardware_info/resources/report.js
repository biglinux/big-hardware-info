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

// Search: shows the cards and disclosures holding the text, opens a disclosure
// with a match, and keeps the sidebar entries of the sections that match.
function filterContent() {
    const filter = document.getElementById('searchInput').value.trim().toUpperCase();
    const matches = element => element.textContent.toUpperCase().includes(filter);
    document.querySelectorAll('details[data-search-opened]').forEach(details => {
        details.open = false;
        details.removeAttribute('data-search-opened');
    });
    const matchingSections = new Set();

    document.querySelectorAll('.section-anchor').forEach(section => {
        section.querySelectorAll('.card, details').forEach(block => {
            block.style.display = '';
        });
        section.classList.remove('search-match');
        const title = section.querySelector('h2');
        let sectionHasMatch = filter === '' || (title !== null && matches(title));
        if (!sectionHasMatch) {
            // The cards and disclosures that no other card or disclosure holds.
            const blocks = [...section.querySelectorAll('.card, details')].filter(
                block => block.parentElement.closest('.card, details, .section-anchor') === section
            );
            blocks.forEach(block => {
                if (!matches(block)) {
                    block.style.display = 'none';
                    return;
                }
                sectionHasMatch = true;
                if (block.tagName !== 'DETAILS') {
                    return;
                }
                if (!block.open) {
                    block.open = true;
                    block.setAttribute('data-search-opened', 'true');
                }
                const cards = [...block.querySelectorAll('.card')];
                if (cards.some(matches)) {
                    cards.filter(card => !matches(card)).forEach(card => {
                        card.style.display = 'none';
                    });
                }
            });
        }
        section.style.display = sectionHasMatch ? '' : 'none';
        if (sectionHasMatch) {
            matchingSections.add(section.id);
            if (filter !== '') {
                section.classList.add('search-match');
            }
        }
    });

    document.querySelectorAll('.nav-item').forEach(nav => {
        const shown = matchingSections.has(nav.dataset.target) || matches(nav);
        nav.style.display = shown ? '' : 'none';
    });
}

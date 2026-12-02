const productList = document.getElementById('data');
const loading = document.getElementById('loading');
const errorMessage = document.getElementById('error');
const searchInput = document.getElementById('search');
const categorySelect = document.getElementById('category');
const count = document.getElementById('count');
const emptyMessage = document.getElementById('empty');
const toolbar = document.getElementById('toolbar');
let products = [];

function makeElement(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
}

function renderProducts() {
    const query = searchInput.value.trim().toLowerCase();
    const category = categorySelect.value;
    const filtered = products.filter(product => {
        const matchesSearch = `${product.title} ${product.description} ${product.category}`.toLowerCase().includes(query);
        return matchesSearch && (category === 'all' || product.category === category);
    });

    productList.replaceChildren();
    count.textContent = `Showing ${filtered.length} of ${products.length} products`;
    emptyMessage.hidden = filtered.length !== 0;

    filtered.forEach((product, index) => {
        const item = makeElement('li', 'product');
        item.style.animationDelay = `${Math.min(index, 10) * 35}ms`;

        const imageFrame = makeElement('div', 'product-image');
        const image = document.createElement('img');
        image.src = product.thumbnail;
        image.alt = product.title;
        image.loading = 'lazy';
        imageFrame.append(image);

        const copy = makeElement('div', 'product-copy');
        const meta = makeElement('div', 'product-meta');
        meta.append(
            makeElement('span', 'category', product.category || 'Uncategorized'),
            makeElement('span', 'rating', `★ ${Number(product.rating || 0).toFixed(1)}`)
        );

        const title = makeElement('h2', '', product.title);
        const description = makeElement('p', 'description', product.description);
        const footer = makeElement('div', 'product-footer');
        const price = makeElement('span', 'price', `$${Number(product.price || 0).toFixed(2)}`);
        const discount = makeElement('span', 'discount', product.discountPercentage
            ? `${Math.round(product.discountPercentage)}% off`
            : ' ');
        footer.append(price, discount);
        copy.append(meta, title, description, footer);
        item.append(imageFrame, copy);
        productList.append(item);
    });
}

async function loadData() {
    loading.hidden = false;
    errorMessage.hidden = true;
    productList.setAttribute('aria-busy', 'true');

    try {
        const response = await fetch('https://dummyjson.com/products');
        if (!response.ok) throw new Error(`Request failed: ${response.status}`);
        const data = await response.json();
        products = Array.isArray(data.products) ? data.products : [];

        const categories = [...new Set(products.map(product => product.category).filter(Boolean))].sort();
        categorySelect.replaceChildren(new Option('All categories', 'all'));
        categories.forEach(category => categorySelect.add(new Option(category, category)));

        toolbar.hidden = false;
        renderProducts();
    } catch {
        errorMessage.hidden = false;
    } finally {
        loading.hidden = true;
        productList.setAttribute('aria-busy', 'false');
    }
}

searchInput.addEventListener('input', renderProducts);
categorySelect.addEventListener('change', renderProducts);
document.getElementById('retry').addEventListener('click', loadData);

loadData();

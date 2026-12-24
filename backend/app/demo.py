"""Synthetic, intentionally defective web application served exclusively by browser routing."""

BAD_IMAGE = '<img src="/product.svg" width="72" height="72">'
GOOD_IMAGE = (
    '<img src="/product.svg" width="72" height="72" alt="Blue canvas backpack">'
)
BAD_LINK = '<a href="/missing">Shipping information</a>'
GOOD_LINK = '<a href="/shipping">Shipping information</a>'
BAD_INPUT = '<input type="email" placeholder="Email address">'
GOOD_INPUT = '<label for="newsletter">Email address</label><input id="newsletter" type="email" placeholder="Email address">'

HOME = (
    """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Northstar Store</title><style>
*{box-sizing:border-box}body{margin:0;font:16px system-ui;background:#f5f7f9;color:#152338}header{background:#172942;color:white;padding:22px}main{padding:24px;max-width:900px;margin:auto}.card{background:white;border:1px solid #ddd;border-radius:12px;padding:24px;margin:18px 0}a{color:#175fa8}header a{color:white;margin-right:24px}button{background:#175fa8;color:white;padding:10px;border:0;border-radius:6px}img{display:block}input{padding:10px;max-width:100%}.wide{width:620px;height:35px;background:#dde8f4;border-radius:6px}footer{padding:20px}</style></head><body><header><strong>Northstar Supply</strong><nav><a href="/">Home</a><a href="/catalog">Catalog</a></nav></header><main><h1>Gear for your next adventure</h1><p>Browse our small collection.</p><section class="card">"""
    + BAD_IMAGE
    + """<h2>Canvas backpack</h2><p>₹2,499</p><a href="/catalog">Browse catalog</a></section><section class="card"><h2>Newsletter</h2>"""
    + BAD_INPUT
    + """<button type="button">Subscribe</button></section><div class="wide">Seasonal collection</div><footer>"""
    + BAD_LINK
    + """</footer></main><script>console.error('Inventory widget failed to initialize');</script></body></html>"""
)
CATALOG = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Catalog | Northstar</title></head><body><h1>Catalog</h1><p>Canvas backpack — ₹2,499</p><a href="/">Home</a></body></html>"""
SHIPPING = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Shipping | Northstar</title></head><body><h1>Shipping</h1><p>Standard shipping information.</p><a href="/">Home</a></body></html>"""
SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="72" height="72"><rect width="72" height="72" rx="12" fill="#dbeafe"/><rect x="19" y="18" width="34" height="43" rx="8" fill="#326b9e"/><rect x="26" y="10" width="20" height="14" rx="5" fill="none" stroke="#326b9e" stroke-width="4"/></svg>'
REPAIRS = {
    "Missing image alternative text": (BAD_IMAGE, GOOD_IMAGE),
    "Unlabelled form control": (BAD_INPUT, GOOD_INPUT),
    "Broken internal link": (BAD_LINK, GOOD_LINK),
    "Mobile horizontal overflow": ("width:620px", "width:min(620px,100%)"),
    "Browser console error": (
        "console.error('Inventory widget failed to initialize');",
        "console.info('Inventory widget initialized');",
    ),
}


def fixture(path, home=HOME):
    if path == "/":
        return (200, "text/html", home)
    if path == "/catalog":
        return (200, "text/html", CATALOG)
    if path == "/shipping":
        return (200, "text/html", SHIPPING)
    if path == "/product.svg":
        return (200, "image/svg+xml", SVG)
    if path == "/favicon.ico":
        return (204, "text/plain", "")
    return (404, "text/html", "<h1>Page not found</h1>")

"""SEO / indexing-hygiene tests: canonical redirects, robots, sitemap, page heads.

Run with:  python3 -m pytest tests/ -q
"""
import html
import os
import re

import pytest

os.environ.setdefault('ANTHROPIC_API_KEY', 'test')
os.environ['BASE_URL'] = 'https://ejarihelper.ae'

from app import app  # noqa: E402

CANONICAL = 'https://ejarihelper.ae'

# Every indexable page the sitemap advertises.
PAGES = [
    '/', '/legal-chat', '/ar/legal-chat', '/how-it-works', '/privacy', '/terms',
    '/what-is-ejari', '/ejari-help', '/guides', '/about',
    '/guide/ejari-check', '/guide/ejari-cost', '/guide/ejari-number',
    '/guide/ejari-registration', '/guide/ejari-renewal', '/guide/ejari-cancellation',
    '/guide/ejari-fine', '/guide/tenancy-contract-dubai', '/guide/rental-dispute',
    '/guide/security-deposit-refund-dubai', '/guide/rent-increase-dubai',
    '/guide/eviction-notice-dubai', '/guide/dewa-premises-number',
    '/guide/dewa-activation', '/guide/dewa-transfer',
    '/guide/early-termination-tenancy-contract-dubai',
    '/guide/tenancy-contract-addendum-dubai', '/guide/dubai-housing-fee',
    '/guide/shared-housing-dubai', '/guide/subletting-dubai',
    '/guide/maintenance-landlord-tenant-dubai', '/guide/tenant-not-paying-rent-dubai',
    '/guide/landlord-selling-property-tenant-rights', '/guide/ejari-co-occupants',
    '/guide/tenant-rights-dubai', '/guide/verify-landlord-title-deed',
    '/guide/landlord-cut-utilities-dubai', '/guide/rent-out-property-dubai-without-agent',
    '/guide/ejari-family-visa', '/guide/bounced-rent-cheque-dubai',
    '/guide/landlord-refuses-rent-dubai', '/guide/dewa-account-number',
    '/tools/rent-increase-calculator',
    '/ar/guide/rental-dispute', '/ar/guide/ejari-renewal', '/ar/guide/dewa-premises-number',
    '/ar/guide/shared-housing-dubai', '/ar/guide/landlord-selling-property-tenant-rights',
    '/ar/guide/maintenance-landlord-tenant-dubai', '/ar/guide/tenant-not-paying-rent-dubai',
    '/ar/guide/bounced-rent-cheque-dubai',
]

# Pages that exist in both languages: en-path -> ar-path.
HREFLANG_PAIRS = {
    '/guide/rental-dispute': '/ar/guide/rental-dispute',
    '/guide/ejari-renewal': '/ar/guide/ejari-renewal',
    '/guide/dewa-premises-number': '/ar/guide/dewa-premises-number',
    '/guide/shared-housing-dubai': '/ar/guide/shared-housing-dubai',
    '/guide/landlord-selling-property-tenant-rights': '/ar/guide/landlord-selling-property-tenant-rights',
    '/guide/maintenance-landlord-tenant-dubai': '/ar/guide/maintenance-landlord-tenant-dubai',
    '/guide/tenant-not-paying-rent-dubai': '/ar/guide/tenant-not-paying-rent-dubai',
    '/guide/bounced-rent-cheque-dubai': '/ar/guide/bounced-rent-cheque-dubai',
    '/legal-chat': '/ar/legal-chat',
}


@pytest.fixture()
def client():
    app.config['TESTING'] = True
    with app.test_client() as c:
        yield c


def get(client, path, **kw):
    return client.get(path, base_url=CANONICAL, **kw)


# ── http→https: single-hop 301 ────────────────────────────────────────

@pytest.mark.parametrize('path', ['/', '/guide/ejari-renewal', '/legal-chat', '/terms'])
def test_http_redirects_to_https_in_one_hop(client, path):
    r = client.get(path, base_url='http://ejarihelper.ae',
                   headers={'X-Forwarded-Proto': 'http'})
    assert r.status_code == 301
    assert r.headers['Location'] == f'{CANONICAL}{path}'
    # The target must answer 200 directly — exactly one hop.
    r2 = client.get(path, base_url=CANONICAL, headers={'X-Forwarded-Proto': 'https'})
    assert r2.status_code == 200


def test_http_www_collapses_in_single_hop(client):
    """http + www must be fixed by ONE 301, not a redirect chain."""
    r = client.get('/guide/ejari-renewal', base_url='http://www.ejarihelper.ae',
                   headers={'X-Forwarded-Proto': 'http'})
    assert r.status_code == 301
    assert r.headers['Location'] == f'{CANONICAL}/guide/ejari-renewal'


def test_https_www_collapses_in_single_hop(client):
    r = client.get('/', base_url='https://www.ejarihelper.ae',
                   headers={'X-Forwarded-Proto': 'https'})
    assert r.status_code == 301
    assert r.headers['Location'] == f'{CANONICAL}/'


def test_redirect_preserves_query_string(client):
    r = client.get('/legal-chat?unlocked=1&tid=abc', base_url='http://ejarihelper.ae',
                   headers={'X-Forwarded-Proto': 'http'})
    assert r.status_code == 301
    assert r.headers['Location'] == f'{CANONICAL}/legal-chat?unlocked=1&tid=abc'


def test_https_apex_not_redirected(client):
    r = get(client, '/', headers={'X-Forwarded-Proto': 'https'})
    assert r.status_code == 200


# ── page heads: canonical + hreflang + lengths ────────────────────────

@pytest.mark.parametrize('path', PAGES)
def test_page_serves_200_with_canonical(client, path):
    r = get(client, path, headers={'X-Forwarded-Proto': 'https'})
    assert r.status_code == 200
    body = r.get_data(as_text=True)
    assert '__BASE_URL__' not in body, 'unreplaced placeholder'
    assert f'<link rel="canonical" href="{CANONICAL}{path}">' in body


@pytest.mark.parametrize('path', PAGES)
def test_title_and_description_lengths(client, path):
    body = get(client, path, headers={'X-Forwarded-Proto': 'https'}).get_data(as_text=True)
    title = html.unescape(re.search(r'<title>(.*?)</title>', body).group(1))
    desc = html.unescape(re.search(r'<meta name="description" content="([^"]*)"', body).group(1))
    assert len(title) <= 60, f'{path}: title {len(title)} chars'
    assert len(desc) <= 155, f'{path}: description {len(desc)} chars'


@pytest.mark.parametrize('en,ar', sorted(HREFLANG_PAIRS.items()))
def test_hreflang_full_set_on_both_versions(client, en, ar):
    for path in (en, ar):
        body = get(client, path, headers={'X-Forwarded-Proto': 'https'}).get_data(as_text=True)
        assert f'<link rel="alternate" hreflang="en" href="{CANONICAL}{en}">' in body, path
        assert f'<link rel="alternate" hreflang="ar" href="{CANONICAL}{ar}">' in body, path
        assert f'<link rel="alternate" hreflang="x-default" href="{CANONICAL}{en}">' in body, path


def test_ar_pages_linked_from_en_footers(client):
    """AR pages must be reachable from EN pages (crawl path, ≤3 clicks from home)."""
    body = get(client, '/', headers={'X-Forwarded-Proto': 'https'}).get_data(as_text=True)
    for ar in ['/ar/guide/rental-dispute', '/ar/guide/ejari-renewal',
               '/ar/guide/dewa-premises-number', '/ar/legal-chat']:
        assert f'href="{ar}"' in body, f'homepage missing link to {ar}'


# ── structured data ───────────────────────────────────────────────────

@pytest.mark.parametrize('path', PAGES)
def test_json_ld_parses(client, path):
    import json
    body = get(client, path, headers={'X-Forwarded-Proto': 'https'}).get_data(as_text=True)
    blocks = re.findall(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', body, re.S)
    for b in blocks:
        json.loads(b)


@pytest.mark.parametrize('path', [
    '/guide/ejari-renewal', '/guide/ejari-registration', '/guide/rental-dispute',
    '/guide/security-deposit-refund-dubai', '/guide/rent-increase-dubai',
    '/guide/eviction-notice-dubai', '/guide/ejari-fine',
    '/guide/ejari-check', '/guide/ejari-cost', '/guide/ejari-number',
    '/what-is-ejari', '/ejari-help', '/about',
    '/tools/rent-increase-calculator', '/ar/legal-chat', '/how-it-works',
    '/guide/early-termination-tenancy-contract-dubai',
    '/guide/tenancy-contract-addendum-dubai', '/guide/dubai-housing-fee',
    '/guide/shared-housing-dubai', '/guide/subletting-dubai',
    '/guide/maintenance-landlord-tenant-dubai', '/guide/tenant-not-paying-rent-dubai',
    '/guide/landlord-selling-property-tenant-rights', '/guide/ejari-co-occupants',
    '/guide/tenant-rights-dubai', '/guide/verify-landlord-title-deed',
    '/guide/landlord-cut-utilities-dubai', '/guide/rent-out-property-dubai-without-agent',
    '/guide/ejari-family-visa',
    '/ar/guide/maintenance-landlord-tenant-dubai', '/ar/guide/tenant-not-paying-rent-dubai',
])
def test_faq_schema_present(client, path):
    body = get(client, path, headers={'X-Forwarded-Proto': 'https'}).get_data(as_text=True)
    assert 'FAQPage' in body


# ── robots / llms / sitemap ───────────────────────────────────────────

def test_robots_ai_policy(client):
    body = get(client, '/robots.txt').get_data(as_text=True)
    # Citation and live-fetch agents: the acquisition channel, kept open.
    for bot in ['OAI-SearchBot', 'ChatGPT-User', 'PerplexityBot', 'Perplexity-User',
                'ClaudeBot', 'Claude-User', 'Applebot']:
        assert f'User-agent: {bot}\nAllow: /' in body, bot
    # Training crawlers and training control tokens: opted out.
    for bot in ['GPTBot', 'CCBot', 'Google-Extended', 'Applebot-Extended',
                'Bytespider', 'meta-externalagent', 'Amazonbot']:
        assert f'User-agent: {bot}\nDisallow: /\n' in body, bot
    assert 'Content-Signal: search=yes,ai-train=no,use=reference' in body


def test_applebot_extended_is_not_treated_as_a_crawler(client):
    """Applebot-Extended grants permission to train Apple Intelligence; it
    fetches nothing. Allowing it while declaring ai-train=no contradicts the
    file's own policy, so it belongs in the disallow list, not the allow list."""
    body = get(client, '/robots.txt').get_data(as_text=True)
    assert 'User-agent: Applebot-Extended\nAllow: /' not in body
    assert 'User-agent: Applebot-Extended\nDisallow: /' in body
    assert 'Disallow: /legal-chat/message' in body
    assert 'Disallow: /legal-chat/create-payment' in body
    assert f'Sitemap: {CANONICAL}/sitemap.xml' in body


def test_llms_txt(client):
    r = get(client, '/llms.txt')
    body = r.get_data(as_text=True)
    assert r.status_code == 200
    from app import CONTRACT_PRICE_AED, LEGAL_PRICE_AED
    assert f'AED {CONTRACT_PRICE_AED}' in body and f'AED {LEGAL_PRICE_AED}' in body
    assert f'{CANONICAL}/legal-chat' in body
    assert f'{CANONICAL}/guide/rental-dispute' in body


def test_sitemap_covers_all_pages(client):
    body = get(client, '/sitemap.xml').get_data(as_text=True)
    for path in PAGES:
        if path in ('/privacy',):
            continue
        assert f'<loc>{CANONICAL}{path}</loc>' in body, path
    # hreflang clusters for AR twins
    assert body.count('hreflang="ar"') == len(HREFLANG_PAIRS) * 2


def test_unknown_guide_returns_404_not_a_soft_404(client):
    """A page that does not exist must say 404 — bouncing to the homepage is a
    soft 404 in Google's eyes and hides the broken link from the visitor."""
    for path in ('/guide/does-not-exist', '/tools/does-not-exist',
                 '/ar/guide/does-not-exist', '/no-such-page'):
        r = get(client, path, headers={'X-Forwarded-Proto': 'https'})
        assert r.status_code == 404, path
        body = r.get_data(as_text=True)
        assert 'noindex' in body, path
        # The 404 page routes people back into the site.
        assert '/legal-chat' in body and '/guide/ejari-registration' in body, path


# ── URL-shape normalisation: no 404s for variants of real pages ───────

@pytest.mark.parametrize('variant,canonical', [
    ('/guide/ejari-renewal/', '/guide/ejari-renewal'),
    ('/guide/ejari-renewal.html', '/guide/ejari-renewal'),
    ('/guide/Ejari-Renewal', '/guide/ejari-renewal'),
    ('/GUIDE/EJARI-RENEWAL/', '/guide/ejari-renewal'),
    ('/legal-chat/', '/legal-chat'),
    ('/how-it-works/', '/how-it-works'),
    ('/how-it-works.html', '/how-it-works'),
    ('/tools/rent-increase-calculator/', '/tools/rent-increase-calculator'),
    ('/ar/guide/ejari-renewal/', '/ar/guide/ejari-renewal'),
    ('/ar/legal-chat/', '/ar/legal-chat'),
    ('/guide//ejari-renewal', '/guide/ejari-renewal'),
    ('/index.html', '/'),
    ('/privacy/', '/privacy'),
    ('/terms/', '/terms'),
])
def test_url_variants_301_to_canonical_then_200(client, variant, canonical):
    r = get(client, variant, headers={'X-Forwarded-Proto': 'https'})
    assert r.status_code == 301, variant
    assert r.headers['Location'] == f'{CANONICAL}{canonical}', variant
    # One hop only: the target answers 200 directly.
    assert get(client, canonical, headers={'X-Forwarded-Proto': 'https'}).status_code == 200


@pytest.mark.parametrize('section,target', [
    ('/guide', '/guides'),
    ('/guide/', '/guides'),
    ('/tools', '/guides'),
    ('/ar', '/ar/legal-chat'),
    ('/ar/', '/ar/legal-chat'),
    ('/ar/guide', '/ar/legal-chat'),
    # The URL Search Console reported, reached by walking up from
    # /download/dld-tenancy-contract.pdf.
    ('/download/', '/guide/tenancy-contract-dubai'),
    ('/download', '/guide/tenancy-contract-dubai'),
])
def test_bare_directory_paths_301_somewhere_real(client, section, target):
    """Crawlers walk up the path tree; these have no index page of their own.
    Each must land on a 200 in ONE hop — a 301 into a 404 is still a 404."""
    r = get(client, section, headers={'X-Forwarded-Proto': 'https'})
    assert r.status_code == 301, section
    assert r.headers['Location'] == f'{CANONICAL}{target}', section
    assert get(client, target, headers={'X-Forwarded-Proto': 'https'}).status_code == 200, section


def test_download_files_themselves_still_serve(client):
    """Only the bare directory redirects — the actual files must not move."""
    for path in ('/download/dld-tenancy-contract.pdf', '/download/dld-tenancy-contract.docx'):
        assert get(client, path, headers={'X-Forwarded-Proto': 'https'}).status_code == 200, path


def test_english_only_guide_under_ar_redirects_to_english_twin(client):
    r = get(client, '/ar/guide/ejari-fine', headers={'X-Forwarded-Proto': 'https'})
    assert r.status_code == 301
    assert r.headers['Location'].endswith('/guide/ejari-fine')
    assert get(client, '/guide/ejari-fine',
               headers={'X-Forwarded-Proto': 'https'}).status_code == 200


def test_variant_and_scheme_collapse_in_one_hop(client):
    """http + www + trailing slash must all be fixed by ONE 301."""
    r = client.get('/guide/ejari-renewal/', base_url='http://www.ejarihelper.ae',
                   headers={'X-Forwarded-Proto': 'http'})
    assert r.status_code == 301
    assert r.headers['Location'] == f'{CANONICAL}/guide/ejari-renewal'


def test_static_assets_are_not_rewritten(client):
    """Static filenames are case-sensitive on disk — normalisation must skip them."""
    for path in ('/static/css/base.css', '/static/og-image.png', '/static/favicon.svg'):
        r = get(client, path, headers={'X-Forwarded-Proto': 'https'})
        assert r.status_code == 200, path


@pytest.mark.parametrize('raw,canonical', [
    ('/static/index.html', '/'),
    ('/static/how-it-works.html', '/how-it-works'),
    ('/static/legal-chat.html', '/legal-chat'),
    ('/static/terms.html', '/terms'),
    ('/static/guide/ejari-fine.html', '/guide/ejari-fine'),
    ('/static/tools/rent-increase-calculator.html', '/tools/rent-increase-calculator'),
    ('/static/ar/legal-chat.html', '/ar/legal-chat'),
    ('/static/ar/guide/ejari-renewal.html', '/ar/guide/ejari-renewal'),
    ('/static/404.html', '/'),
])
def test_raw_static_html_301s_to_the_served_url(client, raw, canonical):
    """The on-disk copies still carry unsubstituted __BASE_URL__ placeholders,
    so a crawler that reaches them sees a duplicate with a broken canonical."""
    r = get(client, raw, headers={'X-Forwarded-Proto': 'https'})
    assert r.status_code == 301, raw
    assert r.headers['Location'] == f'{CANONICAL}{canonical}', raw


def test_post_endpoints_are_not_normalised(client):
    """A 301 on POST would drop the request body — the handler must be reached.
    Sends an invalid rating so nothing is written: 400 proves it got there."""
    r = client.post('/rate', base_url=CANONICAL, json={'stars': 99},
                    headers={'X-Forwarded-Proto': 'https'})
    assert r.status_code == 400


# ── sitemap freshness ─────────────────────────────────────────────────

def test_sitemap_carries_lastmod_and_not_the_ignored_hints(client):
    """Google reads <lastmod> and ignores <changefreq>/<priority> outright.
    A sitemap without lastmod carries no freshness signal at all."""
    body = get(client, '/sitemap.xml').get_data(as_text=True)
    assert body.count('<lastmod>') == body.count('<loc>')
    assert '<changefreq>' not in body
    assert '<priority>' not in body


@pytest.mark.parametrize('path', [
    '/what-is-ejari', '/guide/ejari-cost', '/guide/ejari-registration',
    '/guide/ejari-fine', '/how-it-works',
])
def test_sitemap_lastmod_matches_the_pages_own_datemodified(client, path):
    """The sitemap date is lifted from the page's structured data, so the two
    can never drift apart and contradict each other."""
    sitemap = get(client, '/sitemap.xml').get_data(as_text=True)
    entry = re.search(rf'<loc>{re.escape(CANONICAL + path)}</loc>.*?<lastmod>([\d-]+)</lastmod>',
                      sitemap, re.S)
    assert entry, f'{path} missing from sitemap'
    page = get(client, path, headers={'X-Forwarded-Proto': 'https'}).get_data(as_text=True)
    declared = re.search(r'"dateModified":\s*"([\d-]+)"', page)
    assert declared, f'{path} has no dateModified in its JSON-LD'
    assert entry.group(1) == declared.group(1), path


@pytest.mark.parametrize('path', PAGES)
def test_every_page_declares_a_modification_date(client, path):
    body = get(client, path, headers={'X-Forwarded-Proto': 'https'}).get_data(as_text=True)
    assert re.search(r'"dateModified":\s*"\d{4}-\d{2}-\d{2}"', body), path


# ── snippet + image preview permissions ───────────────────────────────

@pytest.mark.parametrize('path', PAGES)
def test_robots_meta_allows_large_previews(client, path):
    """Without max-image-preview:large the guides cannot win an image-rich
    result, and max-snippet:-1 is what allows a full featured snippet."""
    body = get(client, path, headers={'X-Forwarded-Proto': 'https'}).get_data(as_text=True)
    assert 'max-image-preview:large' in body, path
    assert 'max-snippet:-1' in body, path


# ── E-E-A-T: the non-affiliation disclaimer ───────────────────────────

@pytest.mark.parametrize('path', PAGES)
def test_non_affiliation_disclaimer_on_every_page(client, path):
    """'Ejari' is a Dubai Land Department mark and this domain contains it.
    Saying plainly that the site is independent is both the legal safeguard
    and a trust signal on YMYL content."""
    body = get(client, path, headers={'X-Forwarded-Proto': 'https'}).get_data(as_text=True)
    assert 'eh-f-disc' in body, path
    assert 'dubailand.gov.ae' in body, path


def test_about_page_is_linked_from_every_page(client):
    for path in PAGES:
        body = get(client, path, headers={'X-Forwarded-Proto': 'https'}).get_data(as_text=True)
        assert 'href="/about"' in body, path


# ── intent coverage: one URL per head query ───────────────────────────

@pytest.mark.parametrize('path,phrase', [
    ('/what-is-ejari', 'what is ejari'),
    ('/ejari-help', 'ejari help'),
    ('/guide/ejari-registration', 'how to make an ejari'),
    ('/guide/ejari-cost', 'ejari cost'),
    ('/guide/ejari-check', 'ejari check'),
    ('/guide/ejari-number', 'ejari number'),
])
def test_head_queries_have_a_page_that_targets_them(client, path, phrase):
    """Each head query needs a URL whose title and H1 actually answer it —
    a phrase buried inside another page cannot rank for it."""
    body = get(client, path, headers={'X-Forwarded-Proto': 'https'}).get_data(as_text=True)
    title = html.unescape(re.search(r'<title>(.*?)</title>', body).group(1)).lower()
    h1 = html.unescape(re.sub(r'<[^>]*>', ' ', re.search(r'<h1[^>]*>(.*?)</h1>', body, re.S).group(1))).lower()
    words = phrase.split()
    assert all(w in title for w in words if w not in ('an', 'to', 'how')), f'{path}: title misses "{phrase}"'
    assert all(w in h1 for w in words), f'{path}: h1 misses "{phrase}"'


def test_fee_figure_is_consistent_sitewide(client):
    """The Ejari fee is this site's headline fact and its main competitive
    edge. One stale copy of it anywhere undermines the whole claim."""
    import pathlib
    stale = []
    for f in pathlib.Path('static').rglob('*.html'):
        text = f.read_text(encoding='utf-8')
        for bad in ('122.50', 'AED 215', 'AED 220', 'AED 155', '1–2 days', '1-2 days',
                    '1–2 working days', '1-2 working days'):
            # AED 155 is also DEWA's real Move-in fee total (see DEWA_FEES_*).
            if bad == 'AED 155' and f.name.startswith('dewa-'):
                continue
            if bad in text:
                stale.append(f'{f}: {bad}')
    assert not stale, 'superseded Ejari fee still on: ' + ', '.join(stale)


def test_dewa_fees_are_consistent_sitewide():
    """DEWA fees as published on dewa.gov.ae (checked 23 Oct 2026):
    Move-in AED 125 + 30 = AED 155; Move-to AED 112.50 x2 + 20 + 30 = AED 275;
    supply live within 15 working hours. The old 'AED 100 connection fee' and
    'deposit does not move' claims were wrong and must not come back."""
    import pathlib
    bad = []
    for f in pathlib.Path('static').rglob('*.html'):
        text = f.read_text(encoding='utf-8')
        for stale in ('AED 100 connection', 'connection fee of AED 100', 'AED 100 fee',
                      'deposit does not move', 'no single transfer button',
                      'no single "transfer DEWA account" button'):
            if stale in text:
                bad.append(f'{f}: {stale}')
    act = pathlib.Path('static/guide/dewa-activation.html').read_text(encoding='utf-8')
    mov = pathlib.Path('static/guide/dewa-transfer.html').read_text(encoding='utf-8')
    assert 'AED 155' in act and '15 working hours' in act
    assert 'AED 275' in mov and 'AED 112.50' in mov and '15 working hours' in mov
    assert not bad, '\n'.join(bad)


def test_ejari_fee_constants_add_up_and_literals_match():
    """Guide titles, meta and H1s keep the fee as a literal (they are not
    templated); every one of them must equal the configured fee."""
    import pathlib
    from app import EJARI_FEE_ONLINE, EJARI_FEE_TYPING, EJARI_FEE_PARTS_ONLINE, EJARI_FEE_PARTS_TYPING
    assert round(sum(EJARI_FEE_PARTS_ONLINE.values()), 2) == float(EJARI_FEE_ONLINE)
    assert round(sum(EJARI_FEE_PARTS_TYPING.values()), 2) == float(EJARI_FEE_TYPING)
    allowed = {EJARI_FEE_ONLINE, EJARI_FEE_TYPING}
    bad = []
    for f in pathlib.Path('static').rglob('*.html'):
        if f.name == 'dubai-housing-fee.html':
            continue  # worked housing-fee examples (5% of rent), not Ejari fees
        for line in f.read_text(encoding='utf-8').split('\n'):
            for fee in re.findall(r'AED (\d{3}\.\d{2})', line):
                if float(fee) >= 120 and fee not in allowed:  # totals only, not components
                    bad.append(f'{f}: AED {fee}')
            if re.search(r'\d{3}\.\d{2}', line) and not re.search(r'<title|<meta |<h1', line):
                for fee in re.findall(r'(?<![\d.])(1\d\d\.\d\d|2\d\d\.\d\d)(?![\d])', line):
                    if fee in allowed:
                        bad.append(f'{f}: literal {fee} outside title/meta/h1 — use the token')
    assert not bad, '\n'.join(bad)


def test_prices_come_from_config(client):
    """Every price on every rendered page is the configured one: no stale
    literal, no fake strike-through 'was' price, no unrendered token."""
    import json
    from app import CONTRACT_PRICE_AED, LEGAL_PRICE_AED, LEGAL_FILE_TOPUP_AED
    allowed_offer_prices = {str(CONTRACT_PRICE_AED), str(LEGAL_PRICE_AED)}
    problems = []
    for path in PAGES + ['/404-check-page']:
        body = client.get(path, base_url=CANONICAL, headers={'X-Forwarded-Proto': 'https'}).get_data(as_text=True)
        for token in re.findall(r'__[A-Z0-9_]+__', body):
            if token != '__GA4_ID__':
                problems.append(f'{path}: unrendered {token}')
        for stale in re.findall(r'(?:AED 15|15 AED|AED 30|30 AED)(?![\d,.]\d)(?!\d)', body):
            if '30' in stale and '/dewa-' in path:
                continue  # DEWA's AED 30 registration+knowledge+innovation fees
            if str(CONTRACT_PRICE_AED) not in ('15', '30'):
                problems.append(f'{path}: stale price {stale!r}')
        if 'line-through' in body and ('svc-old' in body or 'pay-old' in body):
            problems.append(f'{path}: strike-through price')
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', body, re.S):
            for m in re.finditer(r'"price":\s*"([^"]+)"', block):
                if m.group(1) not in allowed_offer_prices:
                    problems.append(f'{path}: schema Offer price {m.group(1)}')
    assert not problems, '\n'.join(problems)
    assert LEGAL_FILE_TOPUP_AED > 0


# ── live-site checks (opt in with LIVE_SEO_TESTS=1) ───────────────────

@pytest.mark.skipif(not os.environ.get('LIVE_SEO_TESTS'),
                    reason='hits the live site; set LIVE_SEO_TESTS=1 to run')
def test_live_robots_is_the_apps_own_file():
    """Cloudflare's managed robots.txt used to be prepended to ours and
    contradict it — two groups for one user-agent, resolved differently by
    different parsers. The app must be the only source of truth.
    If this fails: Cloudflare dashboard -> AI Crawl Control -> Managed robots.txt.

    Sends a browser User-Agent deliberately: Cloudflare 403s the default
    Python-urllib agent, which would fail the test for the wrong reason.
    """
    import urllib.request
    req = urllib.request.Request('https://ejarihelper.ae/robots.txt', headers={
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                      'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36'})
    with urllib.request.urlopen(req, timeout=20) as r:
        body = r.read().decode()
    assert 'Cloudflare Managed content' not in body, (
        "Cloudflare is injecting its own robots.txt ahead of the app's")
    # The citation agents must not be disallowed by anything.
    for bot in ['OAI-SearchBot', 'ChatGPT-User', 'PerplexityBot', 'Perplexity-User',
                'ClaudeBot', 'Claude-User', 'Applebot']:
        assert f'User-agent: {bot}\nDisallow: /\n' not in body, f'{bot} disallowed'
        assert f'User-agent: {bot}\nAllow: /' in body, f'{bot} missing'
    assert 'Content-Signal: search=yes,ai-train=no,use=reference' in body


@pytest.mark.skipif(not os.environ.get('LIVE_SEO_TESTS'),
                    reason='hits the live site; set LIVE_SEO_TESTS=1 to run')
@pytest.mark.parametrize('bot,ua', [
    ('OAI-SearchBot', 'Mozilla/5.0 (compatible; OAI-SearchBot/1.0; +https://openai.com/searchbot)'),
    ('ChatGPT-User', 'Mozilla/5.0 (compatible; ChatGPT-User/1.0; +https://openai.com/bot)'),
    ('PerplexityBot', 'Mozilla/5.0 (compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)'),
    ('Perplexity-User', 'Mozilla/5.0 (compatible; Perplexity-User/1.0; +https://perplexity.ai/perplexity-user)'),
    ('ClaudeBot', 'Mozilla/5.0 (compatible; ClaudeBot/1.0; +claudebot@anthropic.com)'),
    ('Claude-User', 'Mozilla/5.0 (compatible; Claude-User/1.0; +Claude-User@anthropic.com)'),
    ('Googlebot', 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)'),
    ('bingbot', 'Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)'),
])
def test_live_citation_crawlers_are_not_blocked_at_the_edge(bot, ua):
    """robots.txt is irrelevant to a crawler that never gets a response. These
    all returned 403 while Cloudflare's AI crawler block was on, which silently
    removed the site from AI answers — roughly 10% of sessions.
    If this fails: Cloudflare dashboard -> AI Crawl Control -> Crawlers -> Allow.
    """
    import urllib.request, urllib.error
    req = urllib.request.Request('https://ejarihelper.ae/guide/ejari-registration',
                                 headers={'User-Agent': ua})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            assert r.status == 200, f'{bot}: HTTP {r.status}'
    except urllib.error.HTTPError as e:
        raise AssertionError(f'{bot} blocked at the edge: HTTP {e.code}') from None


def test_shared_housing_and_subletting_fact_pins(client):
    """Facts verified 2026-10-26 (Dubai Media Office 11 Mar 2026, DM Circular 1-3-1/2026, Law 26/2007)."""
    sh = client.get('/guide/shared-housing-dubai').get_data(as_text=True)
    assert 'Law No. (4) of 2026' in sh and '8 September 2026' in sh
    assert 'AED 500 to AED 500,000' in sh and 'AED 1 million' in sh
    sub = client.get('/guide/subletting-dubai').get_data(as_text=True)
    assert 'Article 24' in sub and 'Article 25(1)(b)' in sub and 'written consent' in sub
    for p in ('/guide/dewa-premises-number', '/'):
        assert '24 hours' not in client.get(p).get_data(as_text=True)


def test_family_visa_and_dewa_deposit_fact_pins(client):
    """Facts verified 2026-11-23 in Chrome (cloud gets 403): GDRFA Dubai services
    d551ce7b (family entry permit) and bf409606 / 95222a46 (family residence issue /
    renewal), u.ae family residence page (27 Feb 2026), DEWA Move-in and Move-out pages.
    GDRFA does NOT name Ejari as a required document — the page must not claim it does."""
    v = client.get('/guide/ejari-family-visa').get_data(as_text=True)
    for fact in ('AED 4,000 a month, or AED 3,000', 'AED 200 + 5% VAT', '+ AED 500',
                 '48 hours', '60 days', 'Under 25', 'AED 20'):
        assert fact in v, fact
    assert 'Ejari is required for' not in v and 'GDRFA requires an Ejari' not in v
    d = client.get('/guide/security-deposit-refund-dubai').get_data(as_text=True)
    assert 'AED 2,000' in d and 'AED 4,000' in d and '24 working hours' in d


def test_maintenance_and_nonpayment_fact_pins(client):
    """Facts verified 2026-11-02 against Law 26/2007 text (dlp.dubai.gov.ae) and the RDC fee page."""
    m = client.get('/guide/maintenance-landlord-tenant-dubai').get_data(as_text=True)
    assert 'Article 16' in m and 'Unless otherwise agreed by the parties' in m
    assert 'Article 17' in m and 'Article 19' in m and 'Article 34' in m
    n = client.get('/guide/tenant-not-paying-rent-dubai').get_data(as_text=True)
    assert 'Article 25(1)(a)' in n and 'thirty (30) days from the date of service' in n
    assert 'Article 31' in n and 'Article 34' in n
    for page in (m, n):
        assert 'AED 15,000' in page and '20,000' in page


def test_sale_and_cooccupant_fact_pins(client):
    """Facts verified 2026-11-09: Law 26/2007 Art. 28; Law 33/2008 amended Art. 25(2)(d) and notice; DLD occupants service page."""
    n = client.get('/guide/landlord-selling-property-tenant-rights').get_data(as_text=True)
    assert 'Article 28' in n and 'fixed term' in n and '12 months' in n
    assert 'Notary Public or by registered mail' in n and 'Article 34' in n
    c = client.get('/guide/ejari-co-occupants').get_data(as_text=True)
    assert 'Manage Occupants Data' in c and 'Emirates ID and date of birth' in c and '800 4488' in c
    assert 'Article 24' in c


def test_tenant_rights_and_title_deed_fact_pins(client):
    """Facts verified 2026-11-16: Law 26/2007 + Law 33/2008 text (dlp.dubai.gov.ae), RDC fee page,
    DLD Verify Title Deed + Property Status Enquiry service pages (no fees, immediate, website + Dubai REST)."""
    r = client.get('/guide/tenant-rights-dubai').get_data(as_text=True)
    for art in ('Art. 7', 'Art. 15', 'Arts. 16–17', 'Art. 28', 'Art. 34', 'Art. 6'):
        assert art in r, art
    assert '12 months' in r and 'AED 20,000' in r and '15,000' in r
    assert '90 days' in r
    d = client.get('/guide/verify-landlord-title-deed').get_data(as_text=True)
    assert 'No fees' in d and 'Immediate' in d and 'Dubai REST' in d and '800 4488' in d
    assert 'Validate Owner and Property' in d and 'AED 177.75' in d
    a = client.get('/ar/guide/maintenance-landlord-tenant-dubai').get_data(as_text=True)
    assert 'المادة 16' in a and 'المادة 34' in a and '15,000' in a and '20,000' in a


def test_utilities_landlord_diy_and_rdc_addon_fee_pins(client):
    """Facts verified 2026-11-23: Law 26/2007 Arts. 12, 16, 20, 22, 31, 34 and Law 33/2008 amended
    Arts. 4, 9, 14 (dlp.dubai.gov.ae); RDC first-instance page: process service AED 100, knowledge
    AED 10, innovation AED 10, PoA AED 25, trustee centre partner fee AED 130 + VAT."""
    u = client.get('/guide/landlord-cut-utilities-dubai').get_data(as_text=True)
    assert 'Article 34' in u and 'police station' in u and 'Article 31' in u and 'Article 16' in u
    assert 'AED 15,000' in u and 'AED 20,000' in u and 'AED 130 + VAT' in u
    n = client.get('/guide/rent-out-property-dubai-without-agent').get_data(as_text=True)
    assert 'four equal instalments in advance' in n and 'Art. 20' in n and 'amended Art. 14' in n
    assert 'AED 177.75' in n and 'AED 219.75' in n
    assert 'two years' not in n  # the 2-year freeze in original Art. 9 was replaced by Law 33/2008
    r = client.get('/guide/rental-dispute').get_data(as_text=True)
    assert 'AED 130 partner fee' in r and 'AED 10 + AED 10' in r and 'AED 25' in r
    a = client.get('/ar/guide/tenant-not-paying-rent-dubai').get_data(as_text=True)
    assert 'المادة 25(1)(أ)' in a and 'المادة 34' in a and '20,000' in a and '15,000' in a and '30 يوماً' in a


def test_bounced_cheque_and_offer_deposit_fact_pins(client):
    """Facts verified 2026-11-30: CBUAE/MoE/MoJ release of 1 Nov 2021 (decriminalisation from
    2 Jan 2022, mandatory partial payment, returned cheque = writ of execution, chequebook ban up
    to 5 years); rdc.gov.ae services: File an Execution - Cheques (AED 100 process service, AED 20
    per eRequest, eRequests after 7 days), Writ of Payment (5 days after notice, 3.5% AED 500-15,000),
    Substantial Enforcement Dispute (AED 5,000 deposit), Offer and Deposit (AED 50 + 10 + 10);
    Law 33/2008 amended Art. 25(1)(a) (30 days from service, notary public or registered mail)."""
    b = client.get('/guide/bounced-rent-cheque-dubai').get_data(as_text=True)
    assert '2 January 2022' in b and 'partial payment' in b.lower() and 'up to 5 years' in b
    assert 'AED 100' in b and 'AED 20' in b and '7 days' in b and 'AED 5,000 deposit' in b
    assert 'five days' in b and 'AED 15,000' in b and '30 days' in b and 'registered mail' in b
    assert 'Decree-Law No. 50' not in b  # article numbers of the 2022 law not verified
    o = client.get('/guide/landlord-refuses-rent-dubai').get_data(as_text=True)
    assert 'AED 50' in o and 'AED 70' in o and 'AED 130' in o and 'replaced with cash' in o
    assert 'Provisional and Summary Actions Judge' in o and '1 business day' in o
    a = client.get('/ar/guide/bounced-rent-cheque-dubai').get_data(as_text=True)
    assert '2 يناير 2022' in a and '5,000' in a and '15,000' in a and 'المادة 25(1)(أ)' in a


def test_embed_calculator_is_frameable_noindexed_and_links_back(client):
    """Backlink programme (2026-11-30): /embed/<tool> is iframed on other sites.
    It must be frameable, stay out of the index and out of the sitemap, and the
    copy-paste code on the tool page must carry a plain HTML link (links inside
    an iframe do not count for the host page)."""
    r = get(client, '/embed/rent-increase-calculator')
    assert r.status_code == 200
    assert 'X-Frame-Options' not in r.headers
    assert 'frame-ancestors' not in r.headers.get('Content-Security-Policy', '')
    assert 'noindex' in r.headers.get('X-Robots-Tag', '')
    body = r.get_data(as_text=True)
    assert 'noindex' in body and '__BASE_URL__' not in body
    assert f'{CANONICAL}/tools/rent-increase-calculator' in body
    assert 'utm_source=embed' in body and 'ehHeight' in body
    assert get(client, '/embed/does-not-exist').status_code == 404
    assert '/embed/' not in get(client, '/sitemap.xml').get_data(as_text=True)
    tool = get(client, '/tools/rent-increase-calculator').get_data(as_text=True)
    assert 'id="embed"' in tool
    assert '&lt;a href="https://ejarihelper.ae/tools/rent-increase-calculator"&gt;Dubai rent increase calculator&lt;/a&gt;' in tool
    assert 'src="https://ejarihelper.ae/embed/rent-increase-calculator"' in tool


def test_dewa_account_number_fact_pins(client):
    """Facts verified 2026-11-30 on dewa.gov.ae in Chrome (cloud gets 403): Bill Explanation
    (Account Number box 'can be used for EasyPay'; Contract Account No. records all financial
    transactions and is quoted in all correspondence; Business Partner unique per customer, used to
    register for other premises; Collective Account for 10 or more accounts); View Bill takes
    account or premise number (9 or 10 digits); Move-in: welcome SMS + email with account number,
    deposit details and payment link on Ejari issuance; Move-out without login: contract account +
    9-digit premise number; Bill Payment FAQ: old premises history 12 months; 04 601 9999.
    The account-number length is NOT stated by DEWA in words — never claim it."""
    d = client.get('/guide/dewa-account-number').get_data(as_text=True)
    assert 'EasyPay' in d and '10 or more accounts' in d and 'welcome email' in d
    assert '9-digit premise number' in d and '12 months' in d and '04 601 9999' in d
    assert 'understand-bill' in d and 'view-bill' in d
    assert '10-digit account' not in d and '10-digit contract' not in d
    p = client.get('/guide/dewa-premises-number').get_data(as_text=True)
    assert '/guide/dewa-account-number' in p

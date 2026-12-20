// Let Her Hoop: connection to the database for forms and anonymous counts.
// The publishable key is safe to include here: it only allows reading published
// listings and calling the three form functions. Everything else is locked.
window.LHH = (() => {
  const URL = 'https://grtexhdpnelopksmkmyt.supabase.co';
  const KEY = 'sb_publishable_LJR5Qd8Np6C4nk3XvZCAAA_BxdBg1sv';
  async function rpc(fn, args, keepalive = false) {
    const r = await fetch(`${URL}/rest/v1/rpc/${fn}`, {
      method: 'POST', keepalive,
      headers: { apikey: KEY, 'Content-Type': 'application/json' },
      body: JSON.stringify(args)
    });
    if (!r.ok) {
      let msg = 'Something went wrong. Please try again.';
      try { const j = await r.json(); if (/bad email/.test(j.message)) msg = 'Please check the email address.'; else if (/too long/.test(j.message)) msg = 'One of the fields is too long.'; } catch {}
      throw new Error(msg);
    }
    return r.status === 204 ? null : r.json().catch(() => null);
  }
  // Also send the same actions to Google Analytics (GA4) and Tag Manager.
  const event = (name, params = {}) => {
    try { (window.dataLayer = window.dataLayer || []).push({ event: name, ...params }); } catch {}
    try { if (window.gtag) gtag('event', name, params); } catch {}
  };
  const GA = { listing_view: 'view_listing', site_click: 'outbound_click', email_click: 'contact_email', phone_click: 'contact_phone', social_click: 'outbound_social', search: 'zip_search' };
  const track = (kind, slug = null, detail = null) => {
    rpc('log_page_event', { p_kind: kind, p_program_slug: slug, p_detail: detail }, true).catch(() => {});
    event(GA[kind] || kind, { program: slug || undefined, detail: detail || undefined });
  };
  // Every link to a program's own site carries Let Her Hoop's name, so the program's analytics credit us.
  const utm = (url, slug, content = 'website') => {
    try { const u = new URL(url); if (!/^https?:$/.test(u.protocol)) return url;
      u.searchParams.set('utm_source', 'letherhoop'); u.searchParams.set('utm_medium', 'referral');
      u.searchParams.set('utm_campaign', 'directory'); u.searchParams.set('utm_content', slug || content); return u.toString();
    } catch { return url; } };
  const mail = (email, programName) => `mailto:${email}?subject=${encodeURIComponent('Found you on Let Her Hoop: question about ' + programName)}&body=${encodeURIComponent('Hi,\n\nI found your program on Let Her Hoop (letherhoop.com) and have a question:\n\n')}`;
  return { rpc, track, event, utm, mail };
})();

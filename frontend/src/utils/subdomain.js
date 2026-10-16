// frontend/src/utils/subdomain.js

/**
 * Clean a string into a valid DNS-compatible subdomain slug
 * (lowercase, letters, numbers, and hyphens; 1-63 chars)
 */
export function slugifySubdomain(text) {
  if (!text) return '';
  return text
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 63);
}

/**
 * Extract tenant subdomain from the current browser URL.
 * Handles:
 * - <subdomain>.localhost (e.g. acme.localhost:5173 -> "acme")
 * - <subdomain>.<domain>.<tld> (e.g. acme.myapp.com -> "acme")
 * - Local storage fallback if on plain localhost/IP during local dev
 */
export function getSubdomainFromUrl() {
  if (typeof window === 'undefined') return null;

  const hostname = window.location.hostname.toLowerCase();
  const parts = hostname.split('.');

  // e.g. "acme.localhost" -> ["acme", "localhost"]
  if (parts.length >= 2 && parts[parts.length - 1] === 'localhost') {
    if (parts[0] !== 'localhost') {
      return parts[0];
    }
  }

  // e.g. "acme.myplatform.com" -> ["acme", "myplatform", "com"]
  if (parts.length >= 3) {
    const reserved = ['www', 'app', 'api', 'stage', 'dev'];
    if (!reserved.includes(parts[0])) {
      return parts[0];
    }
  }

  return null;
}

/**
 * Get active subdomain, checking URL first, then localStorage fallback.
 */
export function getActiveSubdomain() {
  const urlSubdomain = getSubdomainFromUrl();
  if (urlSubdomain) {
    return urlSubdomain;
  }
  return localStorage.getItem('tenant_subdomain') || '';
}

/**
 * Store the current tenant subdomain in localStorage
 */
export function setActiveSubdomain(subdomain) {
  if (subdomain) {
    localStorage.setItem('tenant_subdomain', subdomain.toLowerCase().trim());
  } else {
    localStorage.removeItem('tenant_subdomain');
  }
}

/**
 * Build a full URL navigating to a specific organization subdomain
 */
export function buildTenantUrl(subdomain, path = window.location.pathname) {
  const port = window.location.port ? `:${window.location.port}` : '';
  const protocol = window.location.protocol;
  const hostname = window.location.hostname;

  if (hostname.endsWith('localhost')) {
    return `${protocol}//${subdomain}.localhost${port}${path}`;
  }

  const parts = hostname.split('.');
  if (parts.length >= 3) {
    parts[0] = subdomain;
    return `${protocol}//${parts.join('.')}${port}${path}`;
  }

  return `${protocol}//${subdomain}.${hostname}${port}${path}`;
}

export function navigate(path: '/login' | '/change-password' | '/account') {
  window.history.pushState({}, '', path);
  window.dispatchEvent(new PopStateEvent('popstate'));
}

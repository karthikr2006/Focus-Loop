/* FocusLoop Firebase Cloud Messaging Background Service Worker */
self.addEventListener('push', function (event) {
  let payload = {};
  try {
    payload = event.data ? event.data.json() : {};
  } catch (e) {
    payload = { notification: { title: 'FocusLoop', body: 'You have a new focus alert.' } };
  }

  const notif = payload.notification || {};
  const title = notif.title || 'FocusLoop';
  const options = {
    body: notif.body || 'Check your FocusLoop dashboard.',
    icon: '/static/img/logo.svg',
    badge: '/static/img/logo.svg',
    data: payload.data || {},
  };

  event.waitUntil(self.registration.showNotification(title, options));
});

self.addEventListener('notificationclick', function (event) {
  event.notification.close();
  event.waitUntil(clients.openWindow('/agents'));
});

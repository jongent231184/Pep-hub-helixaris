import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL || '';
export const API_BASE = `${BACKEND_URL}/api`;

const api = axios.create({ baseURL: API_BASE });

// Inject token from localStorage on every request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('ghp_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Normalize a backend product image url (relative /api/uploads/...) to absolute
export const resolveImage = (path) => {
  if (!path) return '';
  if (/^https?:/i.test(path)) return path;
  if (path.startsWith('/')) return `${BACKEND_URL}${path}`;
  return path;
};

export const Auth = {
  register: (data) => api.post('/auth/register', data).then(r => r.data),
  login: (data) => api.post('/auth/login', data).then(r => r.data),
  me: () => api.get('/auth/me').then(r => r.data),
  changePassword: (current_password, new_password) =>
    api.post('/auth/change-password', { current_password, new_password }).then(r => r.data),
  adminResetPassword: (payload) =>
    api.post('/auth/admin/reset-user-password', payload).then(r => r.data),
  forgotPassword: (email) => api.post('/auth/forgot-password', { email }).then(r => r.data),
  resetPassword: (token, new_password) => api.post('/auth/reset-password', { token, new_password }).then(r => r.data),
};

export const Categories = {
  list: () => api.get('/categories').then(r => r.data),
  listAll: () => api.get('/categories/all').then(r => r.data),
  create: (data) => api.post('/categories', data).then(r => r.data),
  update: (id, data) => api.put(`/categories/${id}`, data).then(r => r.data),
  remove: (id) => api.delete(`/categories/${id}`).then(r => r.data),
};

export const Products = {
  list: (params = {}) => api.get('/products', { params }).then(r => r.data),
  listAll: () => api.get('/products/all').then(r => r.data),
  exportBlob: (format = 'csv') => api.get('/products/export', { params: { format }, responseType: 'blob' }).then(r => URL.createObjectURL(r.data)),
  get: (slug) => api.get(`/products/${slug}`).then(r => r.data),
  getById: (id) => api.get(`/products/id/${id}`).then(r => r.data),
  create: (data) => api.post('/products', data).then(r => r.data),
  update: (id, data) => api.put(`/products/${id}`, data).then(r => r.data),
  remove: (id) => api.delete(`/products/${id}`).then(r => r.data),
  // Admin: AI-generate Peptiology-style Research Profile for one product
  generateResearchProfile: (id) =>
    api.post(`/admin/products/${id}/research-profile:generate`).then(r => r.data),
  // Admin: bulk-generate profiles (background job — returns immediately, poll status)
  bulkGenerateResearchProfiles: (overwrite = false) =>
    api.post(`/admin/products/research-profile:generate-all`, null, { params: { overwrite } }).then(r => r.data),
  // Admin: poll status of the bulk research-profile job
  bulkGenerateResearchStatus: () =>
    api.get(`/admin/products/research-profile:job-status`).then(r => r.data),
  // Admin: rewrite storage_handling to the canonical text on every product
  normalizeResearchStorage: () =>
    api.post(`/admin/products/research-profile:normalize-storage`).then(r => r.data),
  productPackStatus: () => api.get('/admin/seed/product-pack-oct-2026').then(r => r.data),
  importProductPack: () => api.post('/admin/seed/product-pack-oct-2026').then(r => r.data),
};

export const Orders = {
  create: (data) => api.post('/orders', data).then(r => r.data),
  mine: () => api.get('/orders/mine').then(r => r.data),
  all: (params = {}) => api.get('/orders/all', { params }).then(r => r.data),
  count: () => api.get('/orders/count').then(r => r.data),
  get: (id) => api.get(`/orders/${id}`).then(r => r.data),
  patch: (id, data) => api.patch(`/orders/${id}`, data).then(r => r.data),
  remove: (id) => api.delete(`/orders/${id}`).then(r => r.data),
  // Admin: download PDF invoice for an order — returns a Blob so we can trigger a browser download.
  downloadInvoicePdf: (id) => api.get(`/orders/admin/${id}/invoice.pdf`, { responseType: 'blob' }).then(r => r.data),
  resendInvoice: (id) => api.post(`/orders/admin/${id}/resend-invoice`).then(r => r.data),
  cardLiveEmail: (id) => api.post(`/orders/admin/${id}/card-live-email`).then(r => r.data),
  resendInvoices: (ids) => api.post('/orders/admin/resend-invoices', { order_ids: ids }).then(r => r.data),
  chooseBankTransfer: (id) => api.post(`/orders/${id}/bank-transfer`).then(r => r.data),
  downloadMyInvoicePdf: (id) => api.get(`/orders/${id}/invoice.pdf`, { responseType: 'blob' }).then(r => r.data),
  // Paylinks
  createPaylink: (data) => api.post('/orders/paylink', data).then(r => r.data),
  listPaylinks: () => api.get('/orders/paylinks').then(r => r.data),
  getPaylink: (id) => api.get(`/orders/pay/${id}`).then(r => r.data),
  setPaylinkAddress: (id, addr) => api.put(`/orders/pay/${id}/address`, addr).then(r => r.data),
};

export const Niftipay = {
  config: () => api.get('/niftipay/config').then(r => r.data),
  createPayment: (orderId) => api.post('/niftipay/create-payment', { order_id: orderId }).then(r => r.data),
  status: (orderId) => api.get(`/niftipay/status/${orderId}`).then(r => r.data),
  syncPending: () => api.post('/niftipay/admin/sync-pending').then(r => r.data),
  refund: (orderId, amount, reason) => api.post(`/niftipay/admin/${orderId}/refund`, { amount, reason }).then(r => r.data),
};

export const Xoala = {
  config: () => api.get('/xoala/config').then(r => r.data),
  createPayment: (orderId) => api.post('/xoala/create-payment', { order_id: orderId }).then(r => r.data),
  status: (orderId) => api.get(`/xoala/status/${orderId}`).then(r => r.data),
  refund: (orderId, amount) => api.post(`/xoala/admin/${orderId}/refund`, { amount }).then(r => r.data),
};

export const Analytics = {
  summary: (days = 30) => api.get('/admin/analytics/summary', { params: { days } }).then(r => r.data),
};

export const Blocklist = {
  list: () => api.get('/admin/blocklist').then(r => r.data),
  create: (data) => api.post('/admin/blocklist', data).then(r => r.data),
  fromOrder: (orderId, reason) => api.post(`/admin/blocklist/from-order/${orderId}`, { reason }).then(r => r.data),
  remove: (id) => api.delete(`/admin/blocklist/${id}`).then(r => r.data),
  matchingOrders: () => api.get('/admin/blocklist/matching-orders').then(r => r.data),
};

export const Sales = {
  summary: () => api.get('/admin/sales/summary').then(r => r.data),
  products: () => api.get('/admin/sales/products').then(r => r.data),
  productOrders: (productId, option) =>
    api.get(`/admin/sales/products/${productId}/orders`, { params: option != null ? { option } : {} }).then(r => r.data),
};

export const Uploads = {
  upload: (file) => {
    const fd = new FormData();
    fd.append('file', file);
    return api.post('/uploads', fd, { headers: { 'Content-Type': 'multipart/form-data' } }).then(r => r.data);
  },
  uploadDocument: (file) => {
    const fd = new FormData();
    fd.append('file', file);
    return api.post('/uploads/document', fd, { headers: { 'Content-Type': 'multipart/form-data' } }).then(r => r.data);
  },
};

export const Coas = {
  list: () => api.get('/coas').then(r => r.data),
  listAll: () => api.get('/coas/all').then(r => r.data),
  create: (data) => api.post('/coas', data).then(r => r.data),
  update: (id, data) => api.put(`/coas/${id}`, data).then(r => r.data),
  remove: (id) => api.delete(`/coas/${id}`).then(r => r.data),
};

export const Coaching = {
  submit: (data) => api.post('/coaching/requests', data).then(r => r.data),
  adminList: () => api.get('/coaching/admin/requests').then(r => r.data),
  adminGet: (id) => api.get(`/coaching/admin/requests/${id}`).then(r => r.data),
  adminUpdate: (id, data) => api.patch(`/coaching/admin/requests/${id}`, data).then(r => r.data),
  adminRemove: (id) => api.delete(`/coaching/admin/requests/${id}`).then(r => r.data),
};

export const Coaches = {
  // Admin
  adminList: () => api.get('/coaching/admin/coaches').then(r => r.data),
  adminCreate: (data) => api.post('/coaching/admin/coaches', data).then(r => r.data),
  adminUpdate: (id, data) => api.put(`/coaching/admin/coaches/${id}`, data).then(r => r.data),
  adminRemove: (id) => api.delete(`/coaching/admin/coaches/${id}`).then(r => r.data),
  // Coach self-service
  me: () => api.get('/coaching/coach/me').then(r => r.data),
  requests: () => api.get('/coaching/coach/requests').then(r => r.data),
  updateRequest: (id, data) => api.patch(`/coaching/coach/requests/${id}`, data).then(r => r.data),
  clients: () => api.get('/coaching/coach/clients').then(r => r.data),
  deactivateClient: (id) => api.delete(`/coaching/coach/clients/${id}`).then(r => r.data),
  // Protocol builder
  clientDetail: (id) => api.get(`/coaching/coach/clients/${id}`).then(r => r.data),
  createProtocol: (clientId, data) => api.post(`/coaching/coach/clients/${clientId}/protocol`, data).then(r => r.data),
  updateProtocol: (id, data) => api.put(`/coaching/coach/protocols/${id}`, data).then(r => r.data),
  deleteProtocol: (id) => api.delete(`/coaching/coach/protocols/${id}`).then(r => r.data),
  addItem: (protoId, data) => api.post(`/coaching/coach/protocols/${protoId}/items`, data).then(r => r.data),
  removeItem: (protoId, itemId) => api.delete(`/coaching/coach/protocols/${protoId}/items/${itemId}`).then(r => r.data),
  addCalendar: (protoId, data) => api.post(`/coaching/coach/protocols/${protoId}/calendar`, data).then(r => r.data),
  removeCalendar: (protoId, entryId) => api.delete(`/coaching/coach/protocols/${protoId}/calendar/${entryId}`).then(r => r.data),
  createPaylink: (protoId, price) => api.post(`/coaching/coach/protocols/${protoId}/paylink`, price != null ? { price } : {}).then(r => r.data),
  vialCalc: (protoId, itemId) => api.get(`/coaching/coach/protocols/${protoId}/items/${itemId}/vial-calc`).then(r => r.data),
  toggleEntryCoach: (protoId, entryId, done) => api.patch(`/coaching/coach/protocols/${protoId}/calendar/${entryId}?done=${done}`).then(r => r.data),
  pushToCart: (protoId, itemId) => api.post(`/coaching/coach/protocols/${protoId}/items/${itemId}/push-to-cart`).then(r => r.data),
  atRisk: () => api.get('/coaching/coach/at-risk').then(r => r.data),
  clientMessages: (clientId) => api.get(`/coaching/coach/clients/${clientId}/messages`).then(r => r.data),
  sendMessage: (clientId, body) => api.post(`/coaching/coach/clients/${clientId}/messages`, { body }).then(r => r.data),
  // Customer self-view
  myProtocol: () => api.get('/coaching/my/protocol').then(r => r.data),
  toggleEntry: (entryId, done) => api.patch(`/coaching/my/calendar/${entryId}?done=${done}`).then(r => r.data),
  myMessages: () => api.get('/coaching/my/messages').then(r => r.data),
  sendMyMessage: (body) => api.post('/coaching/my/messages', { body }).then(r => r.data),
  myPrescribedCart: () => api.get('/coaching/my/prescribed-cart').then(r => r.data),
  consumePrescribedCart: (ids) => api.post('/coaching/my/prescribed-cart/consume', { ids: ids || null }).then(r => r.data),
  // Weigh-ins
  myWeighIns: () => api.get('/coaching/my/weigh-ins').then(r => r.data),
  addMyWeighIn: (date, weight_kg) => api.post('/coaching/my/weigh-ins', { date, weight_kg }).then(r => r.data),
  deleteMyWeighIn: (id) => api.delete(`/coaching/my/weigh-ins/${id}`).then(r => r.data),
  setMyTarget: (target_weight_kg) => api.patch('/coaching/my/target-weight', { target_weight_kg }).then(r => r.data),
  coachWeighIns: (clientId) => api.get(`/coaching/coach/clients/${clientId}/weigh-ins`).then(r => r.data),
  coachSetTarget: (clientId, target_weight_kg) => api.patch(`/coaching/coach/clients/${clientId}/target-weight`, { target_weight_kg }).then(r => r.data),
  // Earnings & payouts (admin controls, coach view-only)
  adminEarningsList: () => api.get('/coaching/admin/coach-earnings').then(r => r.data),
  adminEarningsGet: (coachId) => api.get(`/coaching/admin/coach-earnings/${coachId}`).then(r => r.data),
  adminCreatePayout: (coachId, data) => api.post(`/coaching/admin/coach-earnings/${coachId}/payouts`, data).then(r => r.data),
  adminDeletePayout: (coachId, payoutId) => api.delete(`/coaching/admin/coach-earnings/${coachId}/payouts/${payoutId}`).then(r => r.data),
  myEarnings: () => api.get('/coaching/coach/earnings').then(r => r.data),
  // Tiers & memberships
  plans: () => api.get('/coaching/plans').then(r => r.data),
  adminSavePlans: (plans) => api.put('/coaching/admin/plans', plans).then(r => r.data),
  myMembership: () => api.get('/coaching/my/membership').then(r => r.data),
  membershipCheckout: (tier) => api.post('/coaching/my/membership-checkout', { tier }).then(r => r.data),
  coachMembership: (clientId) => api.get(`/coaching/coach/clients/${clientId}/membership`).then(r => r.data),
  coachMembershipPaylink: (clientId, data) => api.post(`/coaching/coach/clients/${clientId}/membership-paylink`, data).then(r => r.data),
  coachAdjustMembership: (clientId, data) => api.patch(`/coaching/coach/clients/${clientId}/membership`, data).then(r => r.data),
  // Check-ins
  myCheckins: () => api.get('/coaching/my/checkins').then(r => r.data),
  submitCheckin: (data) => api.post('/coaching/my/checkins', data).then(r => r.data),
  coachCheckins: (clientId) => api.get(`/coaching/coach/clients/${clientId}/checkins`).then(r => r.data),
  coachPendingCheckins: () => api.get('/coaching/coach/checkins/pending').then(r => r.data),
  reviewCheckin: (id, data) => api.patch(`/coaching/coach/checkins/${id}`, data).then(r => r.data),
  // Resources
  myResources: () => api.get('/coaching/my/resources').then(r => r.data),
  adminResources: () => api.get('/coaching/admin/resources').then(r => r.data),
  adminAddResource: (data) => api.post('/coaching/admin/resources', data).then(r => r.data),
  adminDeleteResource: (id) => api.delete(`/coaching/admin/resources/${id}`).then(r => r.data),
  // Coach attention + view-as-client
  attention: () => api.get('/coaching/coach/attention').then(r => r.data),
  portalView: (clientId) => api.get(`/coaching/coach/clients/${clientId}/portal-view`).then(r => r.data),
  // Broadcasts
  coachBroadcasts: () => api.get('/coaching/coach/broadcasts').then(r => r.data),
  postBroadcast: (data) => api.post('/coaching/coach/broadcasts', data).then(r => r.data),
  deleteBroadcast: (id) => api.delete(`/coaching/coach/broadcasts/${id}`).then(r => r.data),
  myBroadcasts: () => api.get('/coaching/my/broadcasts').then(r => r.data),
  // Owner KPIs, photos, certificates
  adminKpis: () => api.get('/coaching/admin/kpis').then(r => r.data),
  myPhotos: () => api.get('/coaching/my/photos').then(r => r.data),
  uploadMyPhoto: (file, caption = '', takenOn = '') => { const fd = new FormData(); fd.append('file', file); return api.post(`/coaching/my/photos?caption=${encodeURIComponent(caption)}&taken_on=${encodeURIComponent(takenOn)}`, fd, { headers: { 'Content-Type': 'multipart/form-data' } }).then(r => r.data); },
  deleteMyPhoto: (id) => api.delete(`/coaching/my/photos/${id}`).then(r => r.data),
  coachPhotos: (clientId) => api.get(`/coaching/coach/clients/${clientId}/photos`).then(r => r.data),
  photoBlob: (id) => api.get(`/coaching/photos/${id}`, { responseType: 'blob' }).then(r => URL.createObjectURL(r.data)),
  issueCertificate: (clientId, data) => api.post(`/coaching/coach/clients/${clientId}/certificate`, data).then(r => r.data),
  coachCertificates: (clientId) => api.get(`/coaching/coach/clients/${clientId}/certificates`).then(r => r.data),
  deleteCertificate: (id) => api.delete(`/coaching/coach/certificates/${id}`).then(r => r.data),
  myCertificates: () => api.get('/coaching/my/certificates').then(r => r.data),
  certificateBlob: (id) => api.get(`/coaching/certificates/${id}/pdf`, { responseType: 'blob' }).then(r => URL.createObjectURL(r.data)),
  certificateImageBlob: (id) => api.get(`/coaching/certificates/${id}/image`, { responseType: 'blob' }).then(r => URL.createObjectURL(r.data)),
  // Wall of Wins
  wall: () => api.get('/coaching/wall').then(r => r.data),
  wallImageBlob: (id) => api.get(`/coaching/wall/${id}/image`, { responseType: 'blob' }).then(r => URL.createObjectURL(r.data)),
  shareMyCertificate: (id, shared) => api.patch(`/coaching/my/certificates/${id}/share`, { shared }).then(r => r.data),
  coachShareCertificate: (id, shared) => api.patch(`/coaching/coach/certificates/${id}/share`, { shared }).then(r => r.data),
  // Feedback
  myFeedback: () => api.get('/coaching/my/feedback').then(r => r.data),
  submitFeedback: (data) => api.post('/coaching/my/feedback', data).then(r => r.data),
  coachClientFeedback: (clientId) => api.get(`/coaching/coach/clients/${clientId}/feedback`).then(r => r.data),
  requestFeedback: (clientId, note) => api.post(`/coaching/coach/clients/${clientId}/feedback-request`, { note }).then(r => r.data),
  withdrawFeedbackRequest: (clientId) => api.delete(`/coaching/coach/clients/${clientId}/feedback-request`).then(r => r.data),
  coachAllFeedback: () => api.get('/coaching/coach/feedback').then(r => r.data),
  adminFeedback: () => api.get('/coaching/admin/feedback').then(r => r.data),
  testimonials: () => api.get('/coaching/testimonials').then(r => r.data),
  coachSetClientPhone: (clientId, phone) => api.patch(`/coaching/coach/clients/${clientId}/contact`, { phone }).then(r => r.data),
  mySetPhone: (phone) => api.patch('/coaching/my/contact', { phone }).then(r => r.data),
};

export const PayPal = {
  config: () => api.get('/paypal/config').then(r => r.data),
  createOrder: (orderId) => api.post('/paypal/create-order', { order_id: orderId }).then(r => r.data),
  captureOrder: (orderId, paypalOrderId) => api.post('/paypal/capture-order', { order_id: orderId, paypal_order_id: paypalOrderId }).then(r => r.data),
};

export const Wallid = {
  config: () => api.get('/wallid/config').then(r => r.data),
  createPayment: (orderId) => api.post('/wallid/create-payment', { order_id: orderId }).then(r => r.data),
  verifyStatus: (orderId) => api.get(`/wallid/verify-status/${orderId}`).then(r => r.data),
  syncPending: () => api.post('/wallid/sync-pending').then(r => r.data),
};

export const Square = {
  config: () => api.get('/square/config').then(r => r.data),
  createCheckout: (orderId) => api.post('/square/create-checkout', { order_id: orderId }).then(r => r.data),
  reconcile: (orderId) => api.post('/square/reconcile', { order_id: orderId }).then(r => r.data),
  syncPending: () => api.post('/square/sync-pending').then(r => r.data),
};

export const DosePlans = {
  mine: () => api.get('/dose-plans/mine').then(r => r.data),
  create: (data) => api.post('/dose-plans', data).then(r => r.data),
  remove: (id) => api.delete(`/dose-plans/${id}`).then(r => r.data),
};

export const Ambassadors = {
  // Admin
  adminList: () => api.get('/ambassadors/admin').then(r => r.data),
  adminGet: (id) => api.get(`/ambassadors/admin/${id}`).then(r => r.data),
  resendWelcome: (id) => api.post(`/ambassadors/admin/${id}/resend-welcome`).then(r => r.data),
  adminCreate: (data) => api.post('/ambassadors/admin', data).then(r => r.data),
  adminUpdate: (id, data) => api.put(`/ambassadors/admin/${id}`, data).then(r => r.data),
  adminRemove: (id) => api.delete(`/ambassadors/admin/${id}`).then(r => r.data),
  adminCreatePayout: (id, data) => api.post(`/ambassadors/admin/${id}/payouts`, data).then(r => r.data),  adminDeletePayout: (id, payoutId) => api.delete(`/ambassadors/admin/${id}/payouts/${payoutId}`).then(r => r.data),
  // Ambassador self-service
  me: () => api.get('/ambassadors/me').then(r => r.data),
  orders: () => api.get('/ambassadors/orders').then(r => r.data),
  order: (id) => api.get(`/ambassadors/orders/${id}`).then(r => r.data),
  payouts: () => api.get('/ambassadors/payouts').then(r => r.data),
  createPaylink: (data) => api.post('/ambassadors/paylink', data).then(r => r.data),
  paylinks: () => api.get('/ambassadors/paylinks').then(r => r.data),
};

export const ShippingRestrictions = {
  get: () => api.get('/shipping-restrictions').then(r => r.data),
};

export const Settings = {
  get: () => api.get('/settings').then(r => r.data),
  update: (data) => api.put('/settings', data).then(r => r.data),
};

export const Admin = {
  stats: () => api.get('/admin/stats').then(r => r.data),
  customers: () => api.get('/admin/customers').then(r => r.data),
};

export const Promos = {
  list: () => api.get('/promos').then(r => r.data),
  create: (data) => api.post('/promos', data).then(r => r.data),
  update: (id, data) => api.put(`/promos/${id}`, data).then(r => r.data),
  remove: (id) => api.delete(`/promos/${id}`).then(r => r.data),
  validate: (code, subtotal, shipping) =>
    api.post('/promos/validate', { code, subtotal, shipping }).then(r => r.data),
};

export const Addresses = {
  mine: () => api.get('/addresses/mine').then(r => r.data),
  create: (data) => api.post('/addresses', data).then(r => r.data),
  update: (id, data) => api.put(`/addresses/${id}`, data).then(r => r.data),
  remove: (id) => api.delete(`/addresses/${id}`).then(r => r.data),
};

export default api;

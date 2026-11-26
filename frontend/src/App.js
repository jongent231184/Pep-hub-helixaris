import React from 'react';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { CartProvider } from './context/CartContext';
import { AuthProvider } from './context/AuthContext';
import { StoreProvider } from './context/StoreContext';
import { Toaster } from './components/ui/toaster';
import { Toaster as SonnerToaster } from 'sonner';
import ScrollToTop from './components/ScrollToTop';
import PageViewTracker from './components/PageViewTracker';
import SitePasswordGate from './components/SitePasswordGate';

import Home from './pages/Home';
import About from './pages/About';
import CategoryPage from './pages/CategoryPage';
import ProductDetail from './pages/ProductDetail';
import Cart from './pages/Cart';
import Checkout from './pages/Checkout';
import OrderConfirmation from './pages/OrderConfirmation';
import PayLinkPage from './pages/PayLinkPage';
import Login from './pages/Login';
import ForgotPassword from './pages/ForgotPassword';
import ResetPassword from './pages/ResetPassword';
import Account from './pages/Account';
import Contact from './pages/Contact';
import Bundles from './pages/Bundles';
import Search from './pages/Search';
import Wholesale from './pages/Wholesale';
import Terms from './pages/Terms';
import ResearchUsePolicy from './pages/ResearchUsePolicy';
import PrivacyPolicy from './pages/PrivacyPolicy';
import ShippingPolicy from './pages/ShippingPolicy';
import RefundPolicy from './pages/RefundPolicy';
import PeptideCalculator from './pages/PeptideCalculator';
import Coa from './pages/Coa';

import AdminLayout from './pages/admin/AdminLayout';
import AdminDashboard from './pages/admin/AdminDashboard';
import AdminProducts from './pages/admin/AdminProducts';
import AdminProductForm from './pages/admin/AdminProductForm';
import AdminCategories from './pages/admin/AdminCategories';
import AdminOrders from './pages/admin/AdminOrders';
import AdminTraffic from './pages/admin/AdminTraffic';
import AdminOrderDetail from './pages/admin/AdminOrderDetail';
import AdminOrderInvoice from './pages/admin/AdminOrderInvoice';
import AdminCustomers from './pages/admin/AdminCustomers';
import AdminSettings from './pages/admin/AdminSettings';
import AdminPromos from './pages/admin/AdminPromos';
import AdminPaylinks from './pages/admin/AdminPaylinks';
import AdminAmbassadors from './pages/admin/AdminAmbassadors';
import AdminCoas from './pages/admin/AdminCoas';
import AdminCoachingRequests from './pages/admin/AdminCoachingRequests';
import AdminCoaches from './pages/admin/AdminCoaches';
import AdminCoachEarnings from './pages/admin/AdminCoachEarnings';
import AdminCoachingPlans from './pages/admin/AdminCoachingPlans';
import AdminCoachingKpis from './pages/admin/AdminCoachingKpis';
import PortalLayout from './pages/portal/PortalLayout';
import PortalDashboard from './pages/portal/PortalDashboard';
import { PortalPlan, PortalCheckin, PortalProgress, PortalMessages, PortalResources } from './pages/portal/PortalSections';
import PortalWall from './pages/portal/PortalWall';
import PortalFeedback from './pages/portal/PortalFeedback';
import AdminSales from './pages/admin/AdminSales';

import CoachLayout from './pages/coach/CoachLayout';
import CoachDashboard from './pages/coach/CoachDashboard';
import CoachRequests from './pages/coach/CoachRequests';
import CoachClients from './pages/coach/CoachClients';
import CoachClientDetail from './pages/coach/CoachClientDetail';
import CoachEarnings from './pages/coach/CoachEarnings';
import CoachResources from './pages/coach/CoachResources';

import Coaching from './pages/Coaching';
import Portal from './pages/Portal';

import AmbassadorLayout from './pages/ambassador/AmbassadorLayout';
import AmbassadorDashboard from './pages/ambassador/AmbassadorDashboard';
import AmbassadorOrders from './pages/ambassador/AmbassadorOrders';
import AmbassadorOrderDetail from './pages/ambassador/AmbassadorOrderDetail';
import AmbassadorPayouts from './pages/ambassador/AmbassadorPayouts';
import AmbassadorPayLinks from './pages/ambassador/AmbassadorPayLinks';
import BRAND from './config/brand';

import './App.css';

function App() {
  // Dynamic <title> + favicon per brand (runtime, since build is shared)
  React.useEffect(() => {
    document.title = `${BRAND.name} | ${BRAND.tagline}`;
    const meta = document.querySelector('meta[name="description"]');
    if (meta) meta.setAttribute('content', `${BRAND.fullName} — premium-grade research peptides supplied in the UK. For laboratory research use only.`);
    // Update favicon if brand config provides one
    if (BRAND.logo) {
      let link = document.querySelector("link[rel*='icon']");
      if (!link) {
        link = document.createElement('link');
        link.rel = 'icon';
        document.head.appendChild(link);
      }
      link.href = BRAND.logo;
    }
  }, []);
  return (
    <AuthProvider>
      <StoreProvider>
        <CartProvider>
          <BrowserRouter>
            <ScrollToTop />
            <PageViewTracker />
            <SitePasswordGate>
              <Routes>
              {/* Admin */}
              <Route path="/admin" element={<AdminLayout />}>
                <Route index element={<AdminDashboard />} />
                <Route path="products" element={<AdminProducts />} />
                <Route path="products/new" element={<AdminProductForm />} />
                <Route path="products/:productId" element={<AdminProductForm />} />
                <Route path="categories" element={<AdminCategories />} />
                <Route path="orders" element={<AdminOrders />} />
                <Route path="orders/:orderId" element={<AdminOrderDetail />} />
                <Route path="orders/:orderId/invoice" element={<AdminOrderInvoice />} />
                <Route path="sales" element={<AdminSales />} />
                <Route path="traffic" element={<AdminTraffic />} />
                <Route path="promos" element={<AdminPromos />} />
                <Route path="paylinks" element={<AdminPaylinks />} />
                <Route path="ambassadors" element={<AdminAmbassadors />} />
                <Route path="coas" element={<AdminCoas />} />
                <Route path="coaching" element={<AdminCoachingRequests />} />
                <Route path="coaches" element={<AdminCoaches />} />
                <Route path="coach-earnings" element={<AdminCoachEarnings />} />
                <Route path="coaching-plans" element={<AdminCoachingPlans />} />
                <Route path="coaching-kpis" element={<AdminCoachingKpis />} />
                <Route path="customers" element={<AdminCustomers />} />
                <Route path="settings" element={<AdminSettings />} />
              </Route>

              {/* Ambassador portal */}
              <Route path="/ambassador" element={<AmbassadorLayout />}>
                <Route index element={<AmbassadorDashboard />} />
                <Route path="orders" element={<AmbassadorOrders />} />
                <Route path="orders/:orderId" element={<AmbassadorOrderDetail />} />
                <Route path="payouts" element={<AmbassadorPayouts />} />
                <Route path="paylinks" element={<AmbassadorPayLinks />} />
              </Route>

              {/* Coaching client portal (paid members only) */}
              <Route path="/portal" element={<PortalLayout />}>
                <Route index element={<PortalDashboard />} />
                <Route path="plan" element={<PortalPlan />} />
                <Route path="check-in" element={<PortalCheckin />} />
                <Route path="progress" element={<PortalProgress />} />
                <Route path="messages" element={<PortalMessages />} />
                <Route path="resources" element={<PortalResources />} />
                <Route path="wall" element={<PortalWall />} />
                <Route path="feedback" element={<PortalFeedback />} />
              </Route>
              {/* Coach: view a client's portal as they see it */}
              <Route path="/coach/clients/:clientId/portal" element={<PortalLayout />}>
                <Route index element={<PortalDashboard />} />
                <Route path="plan" element={<PortalPlan />} />
                <Route path="check-in" element={<PortalCheckin />} />
                <Route path="progress" element={<PortalProgress />} />
                <Route path="messages" element={<PortalMessages />} />
                <Route path="resources" element={<PortalResources />} />
                <Route path="wall" element={<PortalWall />} />
                <Route path="feedback" element={<PortalFeedback />} />
              </Route>

              {/* Coach portal */}
              <Route path="/coach" element={<CoachLayout />}>
                <Route index element={<CoachDashboard />} />
                <Route path="requests" element={<CoachRequests />} />
                <Route path="clients" element={<CoachClients />} />
                <Route path="clients/:clientId" element={<CoachClientDetail />} />
                <Route path="earnings" element={<CoachEarnings />} />
                <Route path="resources" element={<CoachResources />} />
              </Route>

              {/* Storefront */}
              <Route path="/" element={<Home />} />
              <Route path="/about-us" element={<About />} />
              <Route path="/bundles" element={<Bundles />} />
              <Route path="/cart" element={<Cart />} />
              <Route path="/checkout" element={<Checkout />} />
              <Route path="/order-confirmation/:orderId" element={<OrderConfirmation />} />
              <Route path="/pay/:orderId" element={<PayLinkPage />} />
              <Route path="/paylink/:orderId" element={<PayLinkPage />} />
              <Route path="/login" element={<Login />} />
              <Route path="/forgot-password" element={<ForgotPassword />} />
              <Route path="/reset-password" element={<ResetPassword />} />
              <Route path="/account" element={<Account />} />
              <Route path="/contact" element={<Contact />} />
              <Route path="/search" element={<Search />} />
              <Route path="/wholesale" element={<Wholesale />} />
              <Route path="/terms" element={<Terms />} />
              <Route path="/research-use-policy" element={<ResearchUsePolicy />} />
              <Route path="/privacy-policy" element={<PrivacyPolicy />} />
              <Route path="/shipping-policy" element={<ShippingPolicy />} />
              <Route path="/refund-policy" element={<RefundPolicy />} />
              <Route path="/peptide-calculator" element={<PeptideCalculator />} />
              <Route path="/coa" element={<Coa />} />
              <Route path="/coas" element={<Coa />} />
              <Route path="/coaching" element={<Coaching />} />
              <Route path="/hub" element={<Portal />} />
              <Route path="/:categorySlug" element={<CategoryPage />} />
              <Route path="/:categorySlug/:productSlug" element={<ProductDetail />} />
              </Routes>
            </SitePasswordGate>
            <Toaster />
            <SonnerToaster richColors position="top-right" />
          </BrowserRouter>
        </CartProvider>
      </StoreProvider>
    </AuthProvider>
  );
}

export default App;

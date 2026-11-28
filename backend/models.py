"""Pydantic models for API and storage."""
from datetime import datetime
from typing import List, Optional, Literal
from pydantic import BaseModel, EmailStr, Field
import uuid


def _id() -> str:
    return str(uuid.uuid4())


# ---------- USERS ----------
class UserCreate(BaseModel):
    email: EmailStr
    password: str
    first_name: Optional[str] = ''
    last_name: Optional[str] = ''


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: str
    email: EmailStr
    first_name: str = ''
    last_name: str = ''
    role: Literal['customer', 'admin', 'ambassador', 'coach'] = 'customer'
    ambassador_code: Optional[str] = None
    commission_rate: Optional[float] = None
    ambassador_active: Optional[bool] = None
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = 'bearer'
    user: UserOut


# ---------- CATEGORIES ----------
class CategoryBase(BaseModel):
    slug: str
    name: str
    image: Optional[str] = ''
    sort_order: int = 0
    visible: bool = True


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(BaseModel):
    slug: Optional[str] = None
    name: Optional[str] = None
    image: Optional[str] = None
    sort_order: Optional[int] = None
    visible: Optional[bool] = None


class CategoryOut(CategoryBase):
    id: str


# ---------- PRODUCTS ----------
class ProductVariant(BaseModel):
    label: str
    price: float = 0.0
    stock: Optional[int] = None  # per-variant stock; falls back to product.stock if None
    vial_strength_mg: Optional[float] = None  # for peptides — mg per vial (drives coach vial calculator)


class ResearchReference(BaseModel):
    citation: str
    url: Optional[str] = None


class ResearchProfile(BaseModel):
    """Peptiology-style Research Profile — enriches the product page with
    literature-grounded scientific content for SEO and educational depth.
    All fields optional so any product can carry as much detail as it has."""
    overview: Optional[str] = ''
    molecular_class: Optional[str] = ''
    molecular_formula: Optional[str] = ''
    molecular_weight: Optional[str] = ''
    sequence: Optional[str] = ''
    receptor_target: Optional[str] = ''
    signalling: Optional[str] = ''
    study_systems: List[str] = Field(default_factory=list)
    areas_of_research: List[str] = Field(default_factory=list)
    key_finding: Optional[str] = ''
    mechanism: Optional[str] = ''
    limitations: Optional[str] = ''
    open_questions: Optional[str] = ''
    storage_handling: Optional[str] = ''
    references: List[ResearchReference] = Field(default_factory=list)
    pubmed_query: Optional[str] = ''  # phrase used for the PubMed deep-link


class ProductBase(BaseModel):
    slug: str
    name: str
    category: str  # category slug
    price: float = 0.0
    was_price: Optional[float] = None
    price_label: Optional[str] = None  # e.g., "Email for wholesale"
    image: Optional[str] = ''
    images: List[str] = Field(default_factory=list)
    description: str = ''
    tagline: Optional[str] = ''
    badge: Optional[str] = ''
    options: List[str] = Field(default_factory=list)  # legacy: labels only
    variants: List[ProductVariant] = Field(default_factory=list)  # per-variant pricing
    stock: int = 999
    visible: bool = True
    featured: bool = False
    research_profile: Optional[ResearchProfile] = None
    # Optional real / scientific peptide name. Used only for AI research-profile
    # generation when the storefront `name` is intentionally obfuscated for SEO
    # (e.g. "C4AGRI" -> Cagrilintide, "Tirz3patide" -> Tirzepatide). Not shown
    # publicly. Leave blank if the storefront name is already the real name.
    research_name: Optional[str] = ''


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    slug: Optional[str] = None
    name: Optional[str] = None
    category: Optional[str] = None
    price: Optional[float] = None
    was_price: Optional[float] = None
    price_label: Optional[str] = None
    image: Optional[str] = None
    images: Optional[List[str]] = None
    description: Optional[str] = None
    tagline: Optional[str] = None
    badge: Optional[str] = None
    options: Optional[List[str]] = None
    variants: Optional[List[ProductVariant]] = None
    stock: Optional[int] = None
    visible: Optional[bool] = None
    featured: Optional[bool] = None
    research_profile: Optional[ResearchProfile] = None
    research_name: Optional[str] = None


class ProductOut(ProductBase):
    id: str
    created_at: datetime
    updated_at: datetime


# ---------- ORDERS ----------
class OrderItem(BaseModel):
    product_id: Optional[str] = None  # null for custom "Other" line items on paylinks
    slug: str
    name: str
    image: str = ''
    option: Optional[str] = None
    qty: int
    price: float


class ShippingAddress(BaseModel):
    first_name: str
    last_name: str
    email: EmailStr
    phone: str
    address1: str
    address2: Optional[str] = ''
    city: str
    postcode: str
    country: str = 'United Kingdom'


class OrderCreate(BaseModel):
    items: List[OrderItem]
    shipping_address: ShippingAddress
    billing_address: Optional[ShippingAddress] = None  # if None, billing == shipping
    subtotal: float
    shipping: float
    total: float
    notes: Optional[str] = ''
    promo_code: Optional[str] = None


class PaylinkItemIn(BaseModel):
    product_id: Optional[str] = None
    name: Optional[str] = None      # required when product_id is null (custom line)
    price: Optional[float] = None   # required when product_id is null (custom line)
    qty: int = 1
    option: Optional[str] = None


class PaylinkCreate(BaseModel):
    items: List[PaylinkItemIn]
    customer_email: Optional[EmailStr] = None
    customer_name: Optional[str] = None
    notes: Optional[str] = ''
    promo_code: Optional[str] = None
    shipping: Optional[float] = None  # if None, use site default


class PaylinkAddress(BaseModel):
    first_name: str
    last_name: str
    email: EmailStr
    phone: str
    address1: str
    address2: Optional[str] = ''
    city: str
    postcode: str
    country: str = 'United Kingdom'


class OrderOut(BaseModel):
    id: str
    order_number: str
    user_id: Optional[str] = None
    items: List[OrderItem]
    shipping_address: ShippingAddress
    billing_address: Optional[ShippingAddress] = None
    subtotal: float
    shipping: float
    total: float
    discount: float = 0
    promo_code: Optional[str] = None
    currency: str = 'GBP'
    payment_status: Literal['pending', 'paid', 'failed', 'refunded', 'partially_refunded'] = 'pending'
    payment_provider: str = 'paypal'
    payment_id: Optional[str] = ''
    payment_source: Optional[str] = None  # 'webhook' | 'polling' | 'manual'
    wallid_api_payment_id: Optional[str] = None
    wallid_status: Optional[str] = None
    status: Literal['pending', 'processing', 'shipped', 'delivered', 'cancelled'] = 'pending'
    source: Optional[str] = None  # 'web' | 'paylink'
    purpose: Optional[str] = None  # e.g. 'coaching_membership'
    tier: Optional[str] = None
    notes: Optional[str] = ''
    invoice_resent_at: Optional[datetime] = None
    invoice_resend_count: Optional[int] = None
    card_live_email_at: Optional[datetime] = None
    paylink_created_by: Optional[str] = None
    paylink_creator_role: Optional[str] = None
    xoala_payment_id: Optional[str] = None
    xoala_amount: Optional[str] = None
    xoala_currency: Optional[str] = None
    xoala_card: Optional[str] = None
    xoala_status: Optional[str] = None
    xoala_refunded_total: Optional[float] = None
    xoala_refunds: Optional[list] = None
    niftipay_order_id: Optional[str] = None
    niftipay_order_key: Optional[str] = None
    niftipay_reference: Optional[str] = None
    niftipay_status: Optional[str] = None
    niftipay_pay_url: Optional[str] = None
    niftipay_total_charged: Optional[str] = None
    niftipay_amount_cents: Optional[int] = None
    niftipay_psp_status: Optional[str] = None
    niftipay_card_brand: Optional[str] = None
    refunded_amount: Optional[float] = None
    refunded_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class OrderStatusUpdate(BaseModel):
    status: Optional[Literal['pending', 'processing', 'shipped', 'delivered', 'cancelled']] = None
    payment_status: Optional[Literal['pending', 'paid', 'failed', 'refunded', 'partially_refunded']] = None
    notes: Optional[str] = None
    order_number: Optional[str] = None  # admin-only renumber


class CounterReset(BaseModel):
    next_seq: int  # next order will be GHP-{seq:03d}


class BlocklistEntryCreate(BaseModel):
    first_name: Optional[str] = ''
    last_name: Optional[str] = ''
    email: Optional[str] = ''
    address1: Optional[str] = ''
    postcode: Optional[str] = ''
    reason: Optional[str] = ''
    kind: Optional[str] = 'customer'  # 'customer' | 'area'
    country: Optional[str] = ''
    postcode_prefix: Optional[str] = ''


class BlocklistEntryOut(BlocklistEntryCreate):
    id: str
    source_order_number: Optional[str] = None
    hits: int = 0
    last_hit_at: Optional[datetime] = None
    last_hit_details: Optional[dict] = None
    created_at: datetime


# ---------- SETTINGS ----------
class Settings(BaseModel):
    site_name: str = 'GHP-Health'
    contact_email: str = 'GHP-Health@outlook.com'
    customer_hours: str = 'Mon - Fri: 9am - 5pm (GMT)'
    tiktok: str = ''
    instagram: str = ''
    wholesale_banner: str = 'Wholesale now available - please email team for further information'
    free_shipping_threshold: float = 50.0
    flat_shipping: float = 4.99
    currency: str = 'GBP'
    currency_symbol: str = '£'
    # Publish controls (Squarespace-style)
    published: bool = False
    site_password: str = ''
    # Legal / compliance (shown in footer + used on merchant applications)
    company_number: str = ''
    registered_address: str = ''
    vat_number: str = ''
    # Community — an invite link (e.g. WhatsApp group) that appears on the
    # order confirmation email + thank-you page after successful checkout.
    # Leave `whatsapp_invite_url` blank to hide the block entirely.
    whatsapp_invite_url: str = ''
    whatsapp_invite_headline: str = 'Join our WhatsApp community'
    whatsapp_invite_body: str = 'Get first-look drops, batch updates, restock alerts and peer discussion — direct from the team.'
    # Manual bank transfer — option is hidden at checkout until account number is set.
    bank_account_name: str = ''
    bank_sort_code: str = ''
    bank_account_number: str = ''
    # Emergency switch — greys out every payment option at checkout / pay links.
    payments_paused: bool = False
    payments_paused_message: str = ''


# ---------- PROMO CODES ----------
class PromoBase(BaseModel):
    code: str
    type: Literal['percent', 'fixed', 'free_shipping'] = 'percent'
    value: float = 0.0  # percent (0-100) or £ amount; ignored for free_shipping
    active: bool = True
    min_subtotal: float = 0.0
    max_uses: Optional[int] = None
    expires_at: Optional[datetime] = None


class PromoCreate(PromoBase):
    pass


class PromoUpdate(BaseModel):
    code: Optional[str] = None
    type: Optional[Literal['percent', 'fixed', 'free_shipping']] = None
    value: Optional[float] = None
    active: Optional[bool] = None
    min_subtotal: Optional[float] = None
    max_uses: Optional[int] = None
    expires_at: Optional[datetime] = None


class PromoOut(PromoBase):
    id: str
    uses: int = 0
    created_at: datetime
    updated_at: datetime


class PromoValidateIn(BaseModel):
    code: str
    subtotal: float
    shipping: float = 0.0


class PromoValidateOut(BaseModel):
    valid: bool
    code: Optional[str] = None
    type: Optional[Literal['percent', 'fixed', 'free_shipping']] = None
    value: float = 0.0
    discount: float = 0.0            # amount deducted from subtotal
    shipping_discount: float = 0.0   # amount deducted from shipping (for free_shipping)
    message: str = ''


# ---------- SAVED ADDRESSES ----------
class AddressBase(BaseModel):
    label: str = ''  # e.g. "Home", "Office"
    first_name: str
    last_name: str
    phone: str = ''
    address1: str
    address2: Optional[str] = ''
    city: str
    postcode: str
    country: str = 'United Kingdom'
    is_default: bool = False


class AddressCreate(AddressBase):
    pass


class AddressUpdate(BaseModel):
    label: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None
    address1: Optional[str] = None
    address2: Optional[str] = None
    city: Optional[str] = None
    postcode: Optional[str] = None
    country: Optional[str] = None
    is_default: Optional[bool] = None


class AddressOut(AddressBase):
    id: str
    user_id: str
    created_at: datetime
    updated_at: datetime


# ---------- AMBASSADORS ----------
class AmbassadorCreate(BaseModel):
    email: EmailStr
    password: str
    first_name: str = ''
    last_name: str = ''
    ambassador_code: str  # promo code they share (uppercase, unique)
    commission_rate: float = 15.0  # % of net sales they earn
    customer_discount: float = 10.0  # % off the code gives to customers


class AmbassadorUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    ambassador_code: Optional[str] = None
    commission_rate: Optional[float] = None
    customer_discount: Optional[float] = None
    ambassador_active: Optional[bool] = None


class PayoutCreate(BaseModel):
    amount: float
    note: str = ''
    order_ids: list[str] = []  # orders whose commission this payout settles


class PayoutOut(BaseModel):
    id: str
    ambassador_user_id: str
    amount: float
    note: str = ''
    order_ids: list[str] = []
    order_numbers: list[str] = []
    created_at: datetime


# ---------- COAs (Certificates of Analysis) ----------
class CoaBase(BaseModel):
    title: str
    product_name: Optional[str] = ''
    batch_number: Optional[str] = ''
    test_date: Optional[str] = ''  # ISO date string 'YYYY-MM-DD'
    notes: Optional[str] = ''
    file_url: str
    file_type: Literal['pdf', 'image'] = 'pdf'
    visible: bool = True
    sort_order: int = 0


class CoaCreate(CoaBase):
    pass


class CoaUpdate(BaseModel):
    title: Optional[str] = None
    product_name: Optional[str] = None
    batch_number: Optional[str] = None
    test_date: Optional[str] = None
    notes: Optional[str] = None
    file_url: Optional[str] = None
    file_type: Optional[Literal['pdf', 'image']] = None
    visible: Optional[bool] = None
    sort_order: Optional[int] = None


class CoaOut(CoaBase):
    id: str
    created_at: datetime
    updated_at: datetime


# ---------- COACHING ----------
CoachingArea = Literal['weightloss', 'peptide_info', 'dosage_guide', 'how_to_guide']
CoachingStatus = Literal['new', 'accepted', 'declined', 'completed']


class CoachingRequestCreate(BaseModel):
    first_name: str
    last_name: str = ''
    email: EmailStr
    phone: Optional[str] = ''
    area: CoachingArea
    message: str = ''
    waiver_accepted: bool  # must be True
    tier: Optional[str] = None  # bronze | silver | gold — chosen plan, None = general query


class CoachingRequestUpdate(BaseModel):
    status: Optional[CoachingStatus] = None
    admin_notes: Optional[str] = None
    assigned_coach_id: Optional[str] = None


class CoachingRequestOut(BaseModel):
    id: str
    first_name: str
    last_name: str = ''
    email: EmailStr
    phone: Optional[str] = ''
    area: CoachingArea
    message: str = ''
    status: CoachingStatus = 'new'
    admin_notes: str = ''
    assigned_coach_id: Optional[str] = None
    waiver_accepted: bool
    tier: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class CoachCreate(BaseModel):
    email: EmailStr
    password: str
    first_name: str = ''
    last_name: str = ''
    bio: str = ''
    default_price: float = 9.99


class CoachUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    bio: Optional[str] = None
    default_price: Optional[float] = None
    coach_active: Optional[bool] = None


class CoachingClient(BaseModel):
    id: str
    coach_id: str
    customer_user_id: Optional[str] = None
    customer_email: EmailStr
    customer_name: str
    request_id: Optional[str] = None
    area: Optional[str] = None
    active: bool = True
    started_at: datetime


# ---------- COACHING PROTOCOLS ----------
class ProtocolItemIn(BaseModel):
    product_id: Optional[str] = None  # link to a store product if applicable
    variant_label: Optional[str] = None  # e.g. "5mg" — matches ProductVariant.label
    name: str  # display name (auto-filled from product if provided)
    dose: str = ''  # legacy display, kept for backwards-compat (e.g. "2.5 mg")
    dose_amount: Optional[float] = None  # numeric dose per administration
    dose_unit: Optional[str] = None  # "mg" | "mcg" | "IU" | "clicks"
    vial_strength_mg: Optional[float] = None  # mg per vial (override for this item)
    frequency: str = ''  # composed display string e.g. "Mon+Wed+Fri · AM"
    freq_days: Optional[list[str]] = None  # e.g. ["Mon","Wed","Fri"] — used to auto-generate calendar
    freq_time: Optional[str] = None  # "AM" | "PM" | "AM+PM"
    notes: str = ''
    kind: str = 'peptide'  # "peptide" | "supplement"


class ProtocolItemOut(ProtocolItemIn):
    id: str


class CalendarEntryIn(BaseModel):
    date: str  # ISO date YYYY-MM-DD
    item_name: str
    dose: str = ''
    time_of_day: str = ''  # e.g. "AM", "PM", "20:00"
    notes: str = ''


class CalendarEntryOut(CalendarEntryIn):
    id: str
    done: bool = False


class ProtocolCreate(BaseModel):
    title: str
    area: Optional[str] = None
    duration_weeks: int = 8
    notes: str = ''


class ProtocolUpdate(BaseModel):
    title: Optional[str] = None
    area: Optional[str] = None
    duration_weeks: Optional[int] = None
    notes: Optional[str] = None
    supplement_plan: Optional[str] = None
    next_review_date: Optional[str] = None  # ISO date shown on client dashboard
    active: Optional[bool] = None


class WeighInIn(BaseModel):
    date: str  # ISO YYYY-MM-DD — one entry per date is enforced upsert-style
    weight_kg: float  # canonical unit; frontend converts from lb if needed


class TargetWeightIn(BaseModel):
    target_weight_kg: Optional[float] = None

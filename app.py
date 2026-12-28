
import os
import uuid
from urllib.parse import quote, urlparse

from flask import (
    Flask, render_template, redirect, url_for,
    request, flash
)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, UserMixin, login_user,
    logout_user, login_required, current_user
)
from werkzeug.security import check_password_hash
from werkzeug.utils import secure_filename
from flask_admin import Admin, AdminIndexView
from flask_admin.contrib.sqla import ModelView
from dotenv import load_dotenv
from sqlalchemy import inspect, text
from wtforms import FileField
from markupsafe import Markup, escape


# =====================================================
# 1. APPLICATION CONFIGURATION
# =====================================================

load_dotenv()

app = Flask(__name__)

app.config["SECRET_KEY"] = os.getenv(
    "SECRET_KEY", "change-this-secret-key"
)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///rogue.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
app.config["UPLOAD_FOLDER"] = os.path.join(
    app.root_path, "static", "images"
)

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

db = SQLAlchemy(app)


# =====================================================
# 2. LOGIN
# =====================================================

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "admin_login"


class AdminUser(UserMixin):

    id = "admin"


@login_manager.user_loader
def load_user(user_id):

    if user_id == "admin":
        return AdminUser()

    return None


# =====================================================
# 3. IMAGE HANDLING
# =====================================================

ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}


def save_uploaded_image(file_data):

    if not file_data or not file_data.filename:
        return None

    original_name = secure_filename(file_data.filename)

    extension = os.path.splitext(
        original_name
    )[1].lower().lstrip(".")

    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValueError(
            "Only JPG, JPEG, PNG and WEBP images are allowed."
        )

    filename = f"{uuid.uuid4().hex}.{extension}"

    save_path = os.path.join(
        app.config["UPLOAD_FOLDER"],
        filename
    )

    file_data.save(save_path)

    return filename


def image_thumbnail(view, context, model, name):

    filename = getattr(model, name, None)

    if not filename:
        return Markup(
            '<span style="color:#888;">No image</span>'
        )

    image_url = url_for(
        "static",
        filename=f"images/{filename}"
    )

    return Markup(
        '<img src="{}" alt="Product image" '
        'style="width:65px;height:65px;object-fit:cover;'
        'border-radius:8px;border:1px solid #ddd;">'
    ).format(escape(image_url))


# =====================================================
# 4. ADMIN TABLE DISPLAY FORMATTERS
# =====================================================

def status_badge(view, context, model, name):

    status = (
        getattr(model, name, "") or ""
    ).strip().upper()

    available = model.is_available

    if available:
        label = "AVAILABLE"
        background = "#16a34a"
    else:
        label = status if status else "SOLD OUT"
        background = "#dc2626"

        if status == "AVAILABLE":
            label = "SOLD OUT"

    return Markup(
        '<span style="display:inline-block;'
        'background:{};'
        'color:#ffffff;'
        'padding:7px 12px;'
        'border-radius:20px;'
        'font-size:11px;'
        'font-weight:800;'
        'letter-spacing:0.5px;'
        'white-space:nowrap;">{}</span>'
    ).format(
        background,
        escape(label)
    )


def price_display(view, context, model, name):

    selling_price = model.price or 0
    previous_price = model.old_price or 0

    current_price = (
        f'<span style="color:#16a34a;'
        f'font-size:16px;font-weight:800;">'
        f'₦{selling_price:,.0f}</span>'
    )

    if previous_price > selling_price > 0:

        discount = round(
            ((previous_price - selling_price) / previous_price) * 100
        )

        return Markup(
            '<div style="display:flex;'
            'flex-direction:column;'
            'align-items:flex-start;'
            'gap:5px;">'

            '{}'

            '<span style="color:#999;'
            'font-size:12px;'
            'text-decoration:line-through;">'
            '₦{:,.0f}</span>'

            '<span style="display:inline-block;'
            'background:#fee2e2;'
            'color:#dc2626;'
            'padding:4px 8px;'
            'border-radius:5px;'
            'font-size:11px;'
            'font-weight:800;">'
            '{}% OFF</span>'

            '</div>'
        ).format(
            Markup(current_price),
            previous_price,
            discount
        )

    return Markup(current_price)


# =====================================================
# 5. PRODUCT DATABASE
# =====================================================

class Watch(db.Model):

    __tablename__ = "watch"

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(100))
    description = db.Column(db.Text)

    price = db.Column(db.Integer, nullable=False)
    old_price = db.Column(db.Integer)

    status = db.Column(
        db.String(50),
        default="AVAILABLE"
    )

    image = db.Column(db.String(200))

    colour = db.Column(db.String(100))
    size = db.Column(db.String(100))

    stock_quantity = db.Column(
        db.Integer,
        nullable=False,
        default=0
    )

    movement = db.Column(db.String(100))
    strap_material = db.Column(db.String(100))
    dial_colour = db.Column(db.String(100))
    water_resistance = db.Column(db.String(100))

    shoe_type = db.Column(db.String(100))

    fit = db.Column(db.String(100))
    material = db.Column(db.String(150))
    gender = db.Column(db.String(50))

    bag_type = db.Column(db.String(100))
    dimensions = db.Column(db.String(150))

    accessory_type = db.Column(db.String(100))

    created_at = db.Column(
        db.DateTime,
        default=db.func.now()
    )

    variants = db.relationship(
        "ProductVariant",
        back_populates="product",
        cascade="all, delete-orphan",
        order_by="ProductVariant.id"
    )

    def get(self, key, default=None):

        return getattr(self, key, default)

    @property
    def is_available(self):

        unavailable = {
            "SOLD OUT",
            "UNAVAILABLE",
            "OUT OF STOCK"
        }

        current_status = (
            self.status or ""
        ).strip().upper()

        if current_status in unavailable:
            return False

        if (self.stock_quantity or 0) > 0:
            return True

        if self.variants:
            return any(
                (variant.stock_quantity or 0) > 0
                for variant in self.variants
            )

        return False

    @property
    def available_variants(self):

        return [
            variant for variant in self.variants
            if (variant.stock_quantity or 0) > 0
        ]


# =====================================================
# 6. LEGACY PRODUCT VARIANTS
# =====================================================

class ProductVariant(db.Model):

    __tablename__ = "product_variant"

    id = db.Column(db.Integer, primary_key=True)

    product_id = db.Column(
        db.Integer,
        db.ForeignKey("watch.id"),
        nullable=False
    )

    colour = db.Column(db.String(100))
    size = db.Column(db.String(50))

    stock_quantity = db.Column(
        db.Integer,
        nullable=False,
        default=0
    )

    product = db.relationship(
        "Watch",
        back_populates="variants"
    )

    def __repr__(self):

        product_name = (
            self.product.name if self.product else "Product"
        )

        return (
            f"{product_name} - "
            f"{self.colour or 'No colour'} - "
            f"{self.size or 'No size'}"
        )


# =====================================================
# 7. ABOUT PAGE
# =====================================================

class AboutContent(db.Model):

    __tablename__ = "about_content"

    id = db.Column(db.Integer, primary_key=True)

    hero_heading = db.Column(db.String(200))
    hero_subheading = db.Column(db.Text)
    hero_image = db.Column(db.String(200))

    story_heading = db.Column(db.String(200))
    story_text = db.Column(db.Text)
    story_image = db.Column(db.String(200))

    philosophy_heading = db.Column(db.String(200))
    philosophy_text = db.Column(db.Text)
    philosophy_image = db.Column(db.String(200))

    closing_heading = db.Column(db.String(200))
    closing_text = db.Column(db.Text)


class AboutGallery(db.Model):

    __tablename__ = "about_gallery"

    id = db.Column(db.Integer, primary_key=True)

    caption = db.Column(db.String(200))
    image = db.Column(db.String(200))

    created_at = db.Column(
        db.DateTime,
        default=db.func.now()
    )


# =====================================================
# 8. BUSINESS CONTACT DETAILS
# =====================================================

class ContactInfo(db.Model):

    __tablename__ = "contact_info"

    id = db.Column(db.Integer, primary_key=True)

    whatsapp_number = db.Column(db.String(50))
    phone_number = db.Column(db.String(50))
    email = db.Column(db.String(150))

    instagram_url = db.Column(db.String(250))
    facebook_url = db.Column(db.String(250))
    tiktok_url = db.Column(db.String(250))

    business_address = db.Column(db.String(250))
    opening_hours = db.Column(db.String(250))

    contact_heading = db.Column(db.String(200))
    contact_message = db.Column(db.Text)


# =====================================================
# 9. ANNOUNCEMENTS
# =====================================================

class Announcement(db.Model):

    __tablename__ = "announcement"

    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text)

    is_active = db.Column(
        db.Boolean,
        default=True
    )

    created_at = db.Column(
        db.DateTime,
        default=db.func.now()
    )


# =====================================================
# 9B. HOMEPAGE SETTINGS
# =====================================================

class HomepageSettings(db.Model):

    __tablename__ = "homepage_settings"

    id = db.Column(db.Integer, primary_key=True)

    hero_image = db.Column(db.String(200))


# =====================================================
# 10. ADMIN SECURITY
# =====================================================

class SecureAdminIndexView(AdminIndexView):

    def is_accessible(self):

        return current_user.is_authenticated

    def inaccessible_callback(self, name, **kwargs):

        return redirect(url_for("admin_login"))


class SecureModelView(ModelView):

    page_size = 20

    def is_accessible(self):

        return current_user.is_authenticated

    def inaccessible_callback(self, name, **kwargs):

        return redirect(url_for("admin_login"))


# =====================================================
# 11. PRODUCT ADMIN
# =====================================================

class CategoryProductAdmin(SecureModelView):

    form_extra_fields = {
        "image_upload": FileField("Upload Product Image")
    }

    form_choices = {
        "status": [
            ("AVAILABLE", "Available"),
            ("SOLD OUT", "Sold Out"),
            ("UNAVAILABLE", "Unavailable")
        ]
    }

    def __init__(
        self,
        model,
        session,
        category_value,
        fields,
        endpoint,
        display_name,
        menu_category
    ):

        self.category_value = category_value

        self.form_columns = fields

        self.column_list = [
            "image",
            "name",
            "price",
            "colour",
            "size",
            "stock_quantity",
            "status",
            "created_at"
        ]

        self.column_formatters = {
            "image": image_thumbnail,
            "price": price_display,
            "status": status_badge
        }

        self.column_labels = {
            "name": "Product Name",
            "description": "Product Description",
            "price": "Price & Discount",
            "old_price": "Previous Price (₦)",
            "status": "Availability",
            "image": "Product Photo",
            "colour": "Colour",
            "size": "Size",
            "stock_quantity": "Stock Available",
            "movement": "Watch Movement",
            "strap_material": "Strap Material",
            "dial_colour": "Dial Colour",
            "water_resistance": "Water Resistance",
            "shoe_type": "Shoe Type",
            "fit": "Fit",
            "material": "Material",
            "gender": "Designed For",
            "bag_type": "Bag Type",
            "dimensions": "Dimensions",
            "accessory_type": "Accessory Type",
            "created_at": "Date Added"
        }

        self.form_labels = {
            "name": "Product Name",
            "description": "Product Description",
            "price": "Selling Price (₦)",
            "old_price": "Previous Price (₦)",
            "status": "Product Availability",
            "image_upload": "Upload Product Photo",
            "colour": "Colour",
            "size": "Size",
            "stock_quantity": "Quantity in Stock",
            "movement": "Movement",
            "strap_material": "Strap Material",
            "dial_colour": "Dial Colour",
            "water_resistance": "Water Resistance",
            "shoe_type": "Shoe Type",
            "fit": "Fit",
            "material": "Material",
            "gender": "Designed For",
            "bag_type": "Bag Type",
            "dimensions": "Dimensions",
            "accessory_type": "Accessory Type"
        }

        self.column_searchable_list = ["name"]
        self.column_filters = ["status"]
        self.column_default_sort = ("id", True)

        self.form_widget_args = {
            "name": {
                "placeholder": "Enter the product name"
            },
            "description": {
                "rows": 5,
                "placeholder": "Describe this product..."
            },
            "price": {
                "placeholder": "Selling price in Naira",
                "min": 0
            },
            "old_price": {
                "placeholder": "Previous price (optional)",
                "min": 0
            },
            "image_upload": {
                "accept": ".jpg,.jpeg,.png,.webp"
            },
            "colour": {
                "placeholder": "e.g. Black, Silver, Blue"
            },
            "size": {
                "placeholder": "e.g. S, M, L, XL or 42"
            },
            "stock_quantity": {
                "placeholder": "Enter available quantity",
                "min": 0
            },
            "movement": {
                "placeholder": "e.g. Quartz or Automatic"
            },
            "strap_material": {
                "placeholder": "e.g. Leather or Stainless Steel"
            },
            "dial_colour": {
                "placeholder": "e.g. Black or Silver"
            },
            "water_resistance": {
                "placeholder": "e.g. 30 metres"
            },
            "shoe_type": {
                "placeholder": "e.g. Sneakers or Loafers"
            },
            "fit": {
                "placeholder": "e.g. Slim, Regular or Relaxed"
            },
            "material": {
                "placeholder": "e.g. Cotton or Leather"
            },
            "gender": {
                "placeholder": "e.g. Men, Women or Unisex"
            },
            "bag_type": {
                "placeholder": "e.g. Backpack or Tote"
            },
            "dimensions": {
                "placeholder": "e.g. 30 x 20 x 10 cm"
            },
            "accessory_type": {
                "placeholder": "e.g. Bracelet or Sunglasses"
            }
        }

        super().__init__(
            model,
            session,
            name=display_name,
            category=menu_category,
            endpoint=endpoint
        )

    def get_query(self):

        return super().get_query().filter(
            Watch.category == self.category_value
        )

    def get_count_query(self):

        return super().get_count_query().filter(
            Watch.category == self.category_value
        )

    def on_model_change(self, form, model, is_created):

        model.category = self.category_value

        uploaded_image = form.image_upload.data

        if uploaded_image and uploaded_image.filename:

            model.image = save_uploaded_image(uploaded_image)

        if model.stock_quantity is None:
            model.stock_quantity = 0

        if model.stock_quantity <= 0:

            model.status = "SOLD OUT"

        elif (model.status or "").strip().upper() in {
            "SOLD OUT",
            "OUT OF STOCK"
        }:

            model.status = "AVAILABLE"


# =====================================================
# 12. CATEGORY-SPECIFIC PRODUCT FORMS
# =====================================================

COMMON_FIELDS = [
    "name",
    "description",
    "price",
    "old_price",
    "status",
    "colour",
    "size",
    "stock_quantity",
    "image_upload"
]

WATCH_FIELDS = COMMON_FIELDS + [
    "movement",
    "strap_material",
    "dial_colour",
    "water_resistance"
]

CLOTHING_FIELDS = COMMON_FIELDS + [
    "material",
    "gender",
    "fit"
]

SHORTS_FIELDS = COMMON_FIELDS + [
    "material",
    "gender",
    "fit"
]

TROUSERS_FIELDS = COMMON_FIELDS + [
    "material",
    "gender",
    "fit"
]

SHOE_FIELDS = COMMON_FIELDS + [
    "shoe_type",
    "material",
    "gender",
    "fit"
]

BAG_FIELDS = COMMON_FIELDS + [
    "bag_type",
    "material",
    "dimensions",
    "gender"
]

ACCESSORY_FIELDS = COMMON_FIELDS + [
    "accessory_type",
    "material",
    "gender"
]

OTHER_FIELDS = COMMON_FIELDS + [
    "material",
    "gender"
]


# =====================================================
# 13. ABOUT CONTENT ADMIN
# =====================================================

class AboutContentAdmin(SecureModelView):

    form_extra_fields = {
        "hero_image_upload": FileField("Upload Hero Image"),
        "story_image_upload": FileField("Upload Story Image"),
        "philosophy_image_upload": FileField("Upload Philosophy Image")
    }

    column_list = [
        "hero_heading",
        "hero_image",
        "story_heading",
        "story_image",
        "philosophy_heading",
        "philosophy_image"
    ]

    column_formatters = {
        "hero_image": image_thumbnail,
        "story_image": image_thumbnail,
        "philosophy_image": image_thumbnail
    }

    form_columns = [
        "hero_heading",
        "hero_subheading",
        "hero_image_upload",
        "story_heading",
        "story_text",
        "story_image_upload",
        "philosophy_heading",
        "philosophy_text",
        "philosophy_image_upload",
        "closing_heading",
        "closing_text"
    ]

    form_labels = {
        "hero_heading": "Main Page Heading",
        "hero_subheading": "Introduction Text",
        "hero_image_upload": "Main About Page Photo",
        "story_heading": "Our Story Heading",
        "story_text": "Our Story",
        "story_image_upload": "Our Story Photo",
        "philosophy_heading": "Our Philosophy Heading",
        "philosophy_text": "Our Philosophy",
        "philosophy_image_upload": "Our Philosophy Photo",
        "closing_heading": "Closing Heading",
        "closing_text": "Closing Message"
    }

    form_widget_args = {
        "hero_subheading": {"rows": 4},
        "story_text": {"rows": 6},
        "philosophy_text": {"rows": 6},
        "closing_text": {"rows": 4}
    }

    can_create = False
    can_delete = False

    def on_model_change(self, form, model, is_created):

        image_fields = {
            "hero_image_upload": "hero_image",
            "story_image_upload": "story_image",
            "philosophy_image_upload": "philosophy_image"
        }

        for upload_field, model_field in image_fields.items():

            uploaded_image = getattr(
                form, upload_field
            ).data

            if uploaded_image and uploaded_image.filename:

                setattr(
                    model,
                    model_field,
                    save_uploaded_image(uploaded_image)
                )


# =====================================================
# 14. ABOUT GALLERY ADMIN
# =====================================================

class AboutGalleryAdmin(SecureModelView):

    form_extra_fields = {
        "image_upload": FileField("Upload Gallery Image")
    }

    column_list = [
        "image",
        "caption",
        "created_at"
    ]

    column_formatters = {
        "image": image_thumbnail
    }

    column_labels = {
        "image": "Gallery Photo",
        "caption": "Photo Caption",
        "created_at": "Date Added"
    }

    form_columns = [
        "caption",
        "image_upload"
    ]

    form_labels = {
        "caption": "Photo Caption",
        "image_upload": "Choose Gallery Photo"
    }

    form_widget_args = {
        "caption": {
            "placeholder": "Short description of this photo"
        },
        "image_upload": {
            "accept": ".jpg,.jpeg,.png,.webp"
        }
    }

    def on_model_change(self, form, model, is_created):

        uploaded_image = form.image_upload.data

        if uploaded_image and uploaded_image.filename:

            model.image = save_uploaded_image(uploaded_image)


# =====================================================
# 15. CONTACT ADMIN
# =====================================================

class ContactInfoAdmin(SecureModelView):

    column_list = [
        "whatsapp_number",
        "phone_number",
        "email"
    ]

    form_columns = [
        "whatsapp_number",
        "phone_number",
        "email",
        "instagram_url",
        "facebook_url",
        "tiktok_url",
        "business_address",
        "opening_hours",
        "contact_heading",
        "contact_message"
    ]

    form_labels = {
        "whatsapp_number": "WhatsApp Number (with country code)",
        "phone_number": "Phone Number",
        "email": "Business Email",
        "instagram_url": "Instagram Profile URL",
        "facebook_url": "Facebook Page URL",
        "tiktok_url": "TikTok Profile URL",
        "business_address": "Business Address",
        "opening_hours": "Opening Hours",
        "contact_heading": "Contact Page Heading",
        "contact_message": "Contact Page Message"
    }

    form_widget_args = {
        "whatsapp_number": {
            "placeholder": "e.g. 2348012345678"
        },
        "phone_number": {
            "placeholder": "Business phone number"
        },
        "email": {
            "placeholder": "Business email address"
        },
        "instagram_url": {
            "placeholder": "https://www.instagram.com/..."
        },
        "facebook_url": {
            "placeholder": "https://www.facebook.com/..."
        },
        "tiktok_url": {
            "placeholder": "https://www.tiktok.com/@..."
        },
        "opening_hours": {
            "placeholder": "e.g. Monday - Saturday, 9am - 6pm"
        },
        "contact_message": {
            "rows": 5
        }
    }

    can_create = False
    can_delete = False


# =====================================================
# 16. ANNOUNCEMENT ADMIN
# =====================================================

class AnnouncementAdmin(SecureModelView):

    column_list = [
        "title",
        "is_active",
        "created_at"
    ]

    column_labels = {
        "title": "Announcement Title",
        "message": "Announcement Message",
        "is_active": "Show on Website",
        "created_at": "Date Created"
    }

    column_searchable_list = [
        "title",
        "message"
    ]

    column_filters = [
        "is_active"
    ]

    column_default_sort = ("created_at", True)

    form_columns = [
        "title",
        "message",
        "is_active"
    ]

    form_labels = {
        "title": "Announcement Title",
        "message": "What Should Customers Know?",
        "is_active": "Display This Announcement"
    }

    form_widget_args = {
        "title": {
            "placeholder": "e.g. New Collection Available"
        },
        "message": {
            "rows": 5,
            "placeholder": "Write your announcement..."
        }
    }


# =====================================================
# 16B. HOMEPAGE SETTINGS ADMIN
# =====================================================

class HomepageSettingsAdmin(SecureModelView):

    form_extra_fields = {
        "hero_image_upload": FileField(
            "Upload Homepage Hero Image"
        )
    }

    column_list = [
        "hero_image"
    ]

    column_formatters = {
        "hero_image": image_thumbnail
    }

    form_columns = [
        "hero_image_upload"
    ]

    form_labels = {
        "hero_image_upload": "Homepage Hero Image"
    }

    form_widget_args = {
        "hero_image_upload": {
            "accept": ".jpg,.jpeg,.png,.webp"
        }
    }

    can_create = False
    can_delete = False

    def on_model_change(self, form, model, is_created):

        uploaded_image = form.hero_image_upload.data

        if uploaded_image and uploaded_image.filename:

            model.hero_image = save_uploaded_image(
                uploaded_image
            )


# =====================================================
# 17. ADMIN MENU
# =====================================================

admin = Admin(
    app,
    name="ROGUE MANAGEMENT",
    index_view=SecureAdminIndexView()
)


# STORE

admin.add_view(CategoryProductAdmin(
    Watch, db.session,
    "Watches", WATCH_FIELDS,
    "products_watches", "Watches",
    "STORE"
))

admin.add_view(CategoryProductAdmin(
    Watch, db.session,
    "Clothing", CLOTHING_FIELDS,
    "products_clothing", "Shirts & Clothing",
    "STORE"
))

admin.add_view(CategoryProductAdmin(
    Watch, db.session,
    "Shorts", SHORTS_FIELDS,
    "products_shorts", "Shorts",
    "STORE"
))

admin.add_view(CategoryProductAdmin(
    Watch, db.session,
    "Trousers", TROUSERS_FIELDS,
    "products_trousers", "Trousers",
    "STORE"
))

admin.add_view(CategoryProductAdmin(
    Watch, db.session,
    "Footwear", SHOE_FIELDS,
    "products_shoes", "Shoes",
    "STORE"
))

admin.add_view(CategoryProductAdmin(
    Watch, db.session,
    "Bags", BAG_FIELDS,
    "products_bags", "Bags",
    "STORE"
))

admin.add_view(CategoryProductAdmin(
    Watch, db.session,
    "Accessories", ACCESSORY_FIELDS,
    "products_accessories", "Accessories",
    "STORE"
))

admin.add_view(CategoryProductAdmin(
    Watch, db.session,
    "Other", OTHER_FIELDS,
    "products_other", "Other Products",
    "STORE"
))


# WEBSITE CONTENT

admin.add_view(HomepageSettingsAdmin(
    HomepageSettings,
    db.session,
    name="Homepage Settings",
    category="WEBSITE CONTENT"
))

admin.add_view(AnnouncementAdmin(
    Announcement,
    db.session,
    name="Announcements",
    category="WEBSITE CONTENT"
))

admin.add_view(AboutContentAdmin(
    AboutContent,
    db.session,
    name="About ROGUE",
    category="WEBSITE CONTENT"
))

admin.add_view(AboutGalleryAdmin(
    AboutGallery,
    db.session,
    name="About Page Gallery",
    category="WEBSITE CONTENT"
))


# BUSINESS INFORMATION

admin.add_view(ContactInfoAdmin(
    ContactInfo,
    db.session,
    name="Contact & Social Media",
    category="BUSINESS INFORMATION"
))


# =====================================================
# 18. DATABASE SETUP AND SAFE COLUMN UPDATES
# =====================================================

with app.app_context():

    db.create_all()

    new_columns = {
        "old_price": "INTEGER",
        "status": "VARCHAR(50)",
        "image": "VARCHAR(200)",
        "movement": "VARCHAR(100)",
        "strap_material": "VARCHAR(100)",
        "dial_colour": "VARCHAR(100)",
        "water_resistance": "VARCHAR(100)",
        "shoe_type": "VARCHAR(100)",
        "fit": "VARCHAR(100)",
        "material": "VARCHAR(150)",
        "gender": "VARCHAR(50)",
        "bag_type": "VARCHAR(100)",
        "dimensions": "VARCHAR(150)",
        "accessory_type": "VARCHAR(100)",
        "colour": "VARCHAR(100)",
        "size": "VARCHAR(100)",
        "stock_quantity": "INTEGER NOT NULL DEFAULT 0",
        "created_at": "DATETIME"
    }

    existing_columns = {
        column["name"]
        for column in inspect(db.engine).get_columns("watch")
    }

    with db.engine.begin() as connection:

        for column_name, column_type in new_columns.items():

            if column_name not in existing_columns:

                connection.execute(text(
                    f'ALTER TABLE watch ADD COLUMN '
                    f'"{column_name}" {column_type}'
                ))

    with db.engine.begin() as connection:

        connection.execute(text(
            "UPDATE watch "
            "SET status = 'AVAILABLE' "
            "WHERE status IS NULL OR TRIM(status) = ''"
        ))

    if Watch.query.count() == 0:

        sample_products = [
            Watch(
                name="Classic Black",
                category="Watches",
                description="A distinctive everyday timepiece.",
                price=25000,
                old_price=30000,
                status="AVAILABLE",
                stock_quantity=1
            ),
            Watch(
                name="Silver Edition",
                category="Watches",
                description="A clean and timeless design.",
                price=28000,
                old_price=35000,
                status="AVAILABLE",
                stock_quantity=1
            ),
            Watch(
                name="Urban Style",
                category="Watches",
                description="A modern statement piece.",
                price=32000,
                old_price=38000,
                status="AVAILABLE",
                stock_quantity=1
            ),
            Watch(
                name="Minimal Classic",
                category="Watches",
                description="Simple design with a refined finish.",
                price=22000,
                old_price=27000,
                status="AVAILABLE",
                stock_quantity=1
            ),
            Watch(
                name="Executive Edition",
                category="Watches",
                description="A bold addition to your collection.",
                price=40000,
                old_price=45000,
                status="AVAILABLE",
                stock_quantity=1
            ),
            Watch(
                name="Sport Edition",
                category="Watches",
                description="Made for everyday movement.",
                price=35000,
                old_price=40000,
                status="AVAILABLE",
                stock_quantity=1
            )
        ]

        db.session.add_all(sample_products)

    if AboutContent.query.count() == 0:
        db.session.add(AboutContent())

    if ContactInfo.query.count() == 0:
        db.session.add(ContactInfo())

    if HomepageSettings.query.count() == 0:
        db.session.add(HomepageSettings())

    db.session.commit()


# =====================================================
# 19. GLOBAL WEBSITE CONTENT
# =====================================================

@app.context_processor
def inject_global_content():

    return {
        "about_content": AboutContent.query.first(),

        "contact_info": ContactInfo.query.first(),

        "about_gallery": AboutGallery.query.order_by(
            AboutGallery.id.desc()
        ).all(),

        "announcements": Announcement.query.filter_by(
            is_active=True
        ).order_by(
            Announcement.created_at.desc()
        ).all()
    }


# =====================================================
# 20. HOME PAGE
# =====================================================

@app.route("/")
def home():

    watches = Watch.query.order_by(
        Watch.id.desc()
    ).limit(5).all()

    homepage_settings = HomepageSettings.query.first()

    return render_template(
        "index.html",
        watches=watches,
        homepage_settings=homepage_settings
    )


# =====================================================
# 21. PRODUCTS PAGE
# =====================================================

@app.route("/products")
def products():

    watches = Watch.query.order_by(
        Watch.id.desc()
    ).all()

    return render_template(
        "products.html",
        watches=watches
    )


# =====================================================
# 22. PRODUCT DETAILS
# =====================================================

@app.route("/product/<int:watch_id>")
def product_detail(watch_id):

    watch = Watch.query.get_or_404(watch_id)

    recommended_watches = Watch.query.filter(
        Watch.id != watch.id
    ).order_by(
        Watch.id.desc()
    ).limit(2).all()

    return render_template(
        "product-detail.html",
        watch=watch,
        recommended_watches=recommended_watches,
        variants=watch.variants,
        available_variants=watch.available_variants,
        is_available=watch.is_available
    )


# =====================================================
# 23. WHATSAPP ORDERING
# =====================================================

@app.route(
    "/product/<int:watch_id>/order",
    methods=["GET", "POST"]
)
def order_product(watch_id):

    watch = Watch.query.get_or_404(watch_id)

    # Orders must be submitted through the form.
    if request.method != "POST":

        flash("Please complete the order form first.")

        return redirect(
            url_for("product_detail", watch_id=watch.id)
        )

    # Check product availability.
    if not watch.is_available:

        flash("Sorry, this product is currently unavailable.")

        return redirect(
            url_for("product_detail", watch_id=watch.id)
        )

    # Get the business WhatsApp number.
    contact = ContactInfo.query.first()

    if not contact or not contact.whatsapp_number:

        flash("WhatsApp ordering is not currently configured.")

        return redirect(
            url_for("product_detail", watch_id=watch.id)
        )

    # CUSTOMER DETAILS
    customer_name = request.form.get(
        "customer_name", ""
    ).strip()

    delivery_address = request.form.get(
        "delivery_address", ""
    ).strip()

    # Customer name is compulsory.
    if not customer_name:

        flash("Please enter your name before continuing.")

        return redirect(
            url_for("product_detail", watch_id=watch.id)
        )

    if len(customer_name) > 100:

        flash("Your name must not exceed 100 characters.")

        return redirect(
            url_for("product_detail", watch_id=watch.id)
        )

    # Delivery address is optional.
    if len(delivery_address) > 500:

        flash("Your delivery address is too long.")

        return redirect(
            url_for("product_detail", watch_id=watch.id)
        )

    # LEGACY PRODUCT VARIANTS
    variant_id = request.form.get("variant_id")
    selected_variant = None

    use_legacy_variants = (
        (watch.stock_quantity or 0) <= 0
        and bool(watch.variants)
    )

    if use_legacy_variants:

        if not variant_id:

            flash("Please select an available colour or size.")

            return redirect(
                url_for("product_detail", watch_id=watch.id)
            )

        try:

            variant_id = int(variant_id)

        except (ValueError, TypeError):

            flash("Please select a valid product option.")

            return redirect(
                url_for("product_detail", watch_id=watch.id)
            )

        selected_variant = ProductVariant.query.filter_by(
            id=variant_id,
            product_id=watch.id
        ).first()

        if (
            not selected_variant
            or (selected_variant.stock_quantity or 0) <= 0
        ):

            flash("That product option is unavailable.")

            return redirect(
                url_for("product_detail", watch_id=watch.id)
            )

    # BUILD THE WHATSAPP MESSAGE
    message_lines = [
        "Hello ROGUE!",
        "",
        "I would like to place an order.",
        "",
        f"Customer Name: {customer_name}",
        f"Product: {watch.name}",
        f"Category: {watch.category or 'Not specified'}",
        f"Price: ₦{(watch.price or 0):,.0f}"
    ]

    # Include the previous price when applicable.
    if watch.old_price and watch.old_price > watch.price:

        message_lines.append(
            f"Previous Price: ₦{watch.old_price:,.0f}"
        )

    # Include delivery address only when provided.
    if delivery_address:

        message_lines.extend([
            "",
            f"Delivery Address: {delivery_address}"
        ])

    # Include the selected product variant.
    if selected_variant:

        message_lines.extend([
            "",
            "Selected Options:",
            f"Colour: {selected_variant.colour or 'Not specified'}",
            f"Size: {selected_variant.size or 'Not specified'}"
        ])

    else:

        if watch.colour:
            message_lines.append(f"Colour: {watch.colour}")

        if watch.size:
            message_lines.append(f"Size: {watch.size}")

    # Include relevant product specifications.
    specifications = [
        ("Movement", watch.movement),
        ("Strap Material", watch.strap_material),
        ("Dial Colour", watch.dial_colour),
        ("Water Resistance", watch.water_resistance),
        ("Shoe Type", watch.shoe_type),
        ("Fit", watch.fit),
        ("Material", watch.material),
        ("Designed For", watch.gender),
        ("Bag Type", watch.bag_type),
        ("Dimensions", watch.dimensions),
        ("Accessory Type", watch.accessory_type)
    ]

    available_specifications = [
        (label, value)
        for label, value in specifications
        if value and str(value).strip()
    ]

    if available_specifications:

        message_lines.extend([
            "",
            "Product Specifications:"
        ])

        for label, value in available_specifications:

            message_lines.append(
                f"{label}: {value}"
            )

    message_lines.extend([
        "",
        "Please confirm availability and delivery details.",
        "Thank you!"
    ])

    message = "\n".join(message_lines)

    # NORMALISE THE WHATSAPP NUMBER.
    # Example Nigerian number: 2348012345678
    whatsapp_number = "".join(
        character
        for character in contact.whatsapp_number
        if character.isdigit()
    )

    if not whatsapp_number:

        flash(
            "The WhatsApp number saved in Business Information is invalid."
        )

        return redirect(
            url_for("product_detail", watch_id=watch.id)
        )

    # ENCODE THE MESSAGE FOR WHATSAPP.
    whatsapp_url = (
        f"https://wa.me/{whatsapp_number}"
        f"?text={quote(message, safe='')}"
    )

    return redirect(whatsapp_url)


# =====================================================
# 24. ABOUT PAGE
# =====================================================

@app.route("/about")
def about():

    content = AboutContent.query.first()

    gallery = AboutGallery.query.order_by(
        AboutGallery.id.desc()
    ).all()

    return render_template(
        "about.html",
        about_content=content,
        about_gallery=gallery
    )


# =====================================================
# 25. CONTACT PAGE
# =====================================================

@app.route("/contact")
def contact():

    contact_info = ContactInfo.query.first()

    return render_template(
        "contact.html",
        contact_info=contact_info
    )


# =====================================================
# 26. ADMIN LOGIN
# =====================================================

@app.route("/admin-login", methods=["GET", "POST"])
def admin_login():

    if current_user.is_authenticated:

        return redirect(url_for("admin.index"))

    if request.method == "POST":

        username = request.form.get(
            "username", ""
        ).strip()

        password = request.form.get("password", "")

        correct_username = os.getenv(
            "ADMIN_USERNAME", ""
        )

        password_hash = os.getenv(
            "ADMIN_PASSWORD_HASH", ""
        )

        if (
            username == correct_username
            and password_hash
            and check_password_hash(password_hash, password)
        ):

            login_user(AdminUser())

            next_page = request.args.get("next")

            if next_page:

                parsed = urlparse(next_page)

                if not parsed.netloc and not parsed.scheme:

                    return redirect(next_page)

            return redirect(url_for("admin.index"))

        flash("Incorrect username or password.")

    return render_template("admin_login.html")


# =====================================================
# 27. ADMIN LOGOUT
# =====================================================

@app.route("/admin-logout")
@login_required
def admin_logout():

    logout_user()

    flash("You have been logged out.")

    return redirect(url_for("admin_login"))


# =====================================================
# 28. START APPLICATION
# =====================================================

if __name__ == "__main__":

    app.run(debug=True)

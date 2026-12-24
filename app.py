
import os
import uuid

from flask import Flask, render_template
from flask_sqlalchemy import SQLAlchemy

from flask_admin import Admin
from flask_admin.contrib.sqla import ModelView
from flask_admin.form.upload import ImageUploadField

from werkzeug.utils import secure_filename


app = Flask(__name__)

# =========================================
# APPLICATION CONFIGURATION
# =========================================

app.config["SECRET_KEY"] = "rogue-development-key-change-before-launch"

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///rogue.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

app.config["UPLOAD_FOLDER"] = os.path.join(
    app.root_path,
    "static",
    "images"
)

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

db = SQLAlchemy(app)


# =========================================
# IMAGE UPLOAD CONFIGURATION
# =========================================

def generate_image_name(obj, file_data):
    original_name = secure_filename(file_data.filename)
    extension = os.path.splitext(original_name)[1].lower()
    return f"{uuid.uuid4().hex}{extension}"


def image_upload_args(label):
    return {
        "label": label,
        "base_path": app.config["UPLOAD_FOLDER"],
        "relative_path": "",
        "namegen": generate_image_name,
        "allowed_extensions": ["jpg", "jpeg", "png", "webp"]
    }


# =========================================
# WATCH DATABASE TABLE
# =========================================

class Watch(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(100))
    description = db.Column(db.Text)

    price = db.Column(db.Integer, nullable=False)
    old_price = db.Column(db.Integer, nullable=True)

    status = db.Column(db.String(50), default="AVAILABLE")

    image = db.Column(db.String(200))

    movement = db.Column(db.String(100))
    strap_material = db.Column(db.String(100))
    dial_colour = db.Column(db.String(100))
    water_resistance = db.Column(db.String(100))

    created_at = db.Column(
        db.DateTime,
        default=db.func.now()
    )

    def get(self, key, default=None):
        return getattr(self, key, default)


# =========================================
# ABOUT PAGE CONTENT
# =========================================

class AboutContent(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    hero_heading = db.Column(
        db.String(150),
        default="NOT MADE TO BLEND."
    )

    hero_subheading = db.Column(db.Text)
    hero_image = db.Column(db.String(200))

    story_heading = db.Column(
        db.String(150),
        default="THE ROGUE STORY"
    )

    story_text = db.Column(db.Text)
    story_image = db.Column(db.String(200))

    philosophy_heading = db.Column(
        db.String(150),
        default="MADE TO STAND APART."
    )

    philosophy_text = db.Column(db.Text)
    philosophy_image = db.Column(db.String(200))

    closing_heading = db.Column(
        db.String(150),
        default="FIND YOUR EDGE."
    )

    closing_text = db.Column(db.Text)


# =========================================
# ABOUT PAGE PHOTO GALLERY
# =========================================

class AboutGallery(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    caption = db.Column(db.String(150))
    image = db.Column(db.String(200), nullable=False)

    created_at = db.Column(
        db.DateTime,
        default=db.func.now()
    )


# =========================================
# CONTACT INFORMATION
# =========================================

class ContactInfo(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    whatsapp_number = db.Column(db.String(30))
    phone_number = db.Column(db.String(30))
    email = db.Column(db.String(150))

    instagram_url = db.Column(db.String(250))
    facebook_url = db.Column(db.String(250))
    tiktok_url = db.Column(db.String(250))

    business_address = db.Column(db.Text)
    opening_hours = db.Column(db.Text)

    contact_heading = db.Column(
        db.String(150),
        default="LET'S TALK."
    )

    contact_message = db.Column(db.Text)


# =========================================
# HOMEPAGE ANNOUNCEMENTS
# =========================================

class Announcement(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(
        db.String(150),
        nullable=False
    )

    message = db.Column(db.Text)

    is_active = db.Column(
        db.Boolean,
        default=True
    )

    created_at = db.Column(
        db.DateTime,
        default=db.func.now()
    )


# =========================================
# ADMIN DASHBOARD
# =========================================

admin = Admin(
    app,
    name="ROGUE Management"
)


# =========================================
# WATCH ADMIN
# =========================================

class WatchAdmin(ModelView):

    column_list = [
        "name",
        "category",
        "price",
        "old_price",
        "status",
        "image"
    ]

    column_searchable_list = [
        "name",
        "category"
    ]

    column_filters = [
        "category",
        "status"
    ]

    form_columns = [
        "name",
        "category",
        "description",
        "price",
        "old_price",
        "status",
        "image",
        "movement",
        "strap_material",
        "dial_colour",
        "water_resistance"
    ]

    form_overrides = {
        "image": ImageUploadField
    }

    form_args = {
        "image": image_upload_args("Watch Photograph")
    }


# =========================================
# ABOUT PAGE ADMIN
# =========================================

class AboutContentAdmin(ModelView):

    name = "About Page"
    category = "Website Content"

    can_create = False
    can_delete = False

    column_list = [
        "hero_heading",
        "story_heading",
        "philosophy_heading"
    ]

    form_columns = [
        "hero_heading",
        "hero_subheading",
        "hero_image",
        "story_heading",
        "story_text",
        "story_image",
        "philosophy_heading",
        "philosophy_text",
        "philosophy_image",
        "closing_heading",
        "closing_text"
    ]

    form_overrides = {
        "hero_image": ImageUploadField,
        "story_image": ImageUploadField,
        "philosophy_image": ImageUploadField
    }

    form_args = {
        "hero_image": image_upload_args("About Page Main Photograph"),
        "story_image": image_upload_args("Story Photograph"),
        "philosophy_image": image_upload_args("Philosophy Photograph")
    }


# =========================================
# ABOUT GALLERY ADMIN
# =========================================

class AboutGalleryAdmin(ModelView):

    name = "About Gallery"
    category = "Website Content"

    column_list = [
        "caption",
        "image",
        "created_at"
    ]

    form_columns = [
        "caption",
        "image"
    ]

    form_overrides = {
        "image": ImageUploadField
    }

    form_args = {
        "image": image_upload_args("Gallery Photograph")
    }


# =========================================
# CONTACT ADMIN
# =========================================

class ContactInfoAdmin(ModelView):

    name = "Contact Information"
    category = "Website Content"

    can_create = False
    can_delete = False

    column_list = [
        "whatsapp_number",
        "phone_number",
        "email"
    ]

    form_columns = [
        "contact_heading",
        "contact_message",
        "whatsapp_number",
        "phone_number",
        "email",
        "instagram_url",
        "facebook_url",
        "tiktok_url",
        "business_address",
        "opening_hours"
    ]


# =========================================
# ANNOUNCEMENT ADMIN
# =========================================

class AnnouncementAdmin(ModelView):

    name = "Announcements"
    category = "Website Content"

    column_list = [
        "title",
        "is_active",
        "created_at"
    ]

    column_searchable_list = [
        "title"
    ]

    column_filters = [
        "is_active"
    ]

    form_columns = [
        "title",
        "message",
        "is_active"
    ]


# =========================================
# REGISTER ADMIN SECTIONS
# =========================================

admin.add_view(WatchAdmin(Watch, db.session))

admin.add_view(AboutContentAdmin(AboutContent, db.session))

admin.add_view(AboutGalleryAdmin(AboutGallery, db.session))

admin.add_view(ContactInfoAdmin(ContactInfo, db.session))

admin.add_view(AnnouncementAdmin(Announcement, db.session))


# =========================================
# INITIAL SAMPLE WATCHES
# =========================================

sample_watches = [

    {
        "name": "ROGUE CHRONO",
        "category": "CHRONOGRAPH",
        "description": "Built to stand apart.",
        "price": 85000,
        "old_price": 100000,
        "status": "NEW ARRIVAL",
        "image": "watch-1.jpg"
    },

    {
        "name": "ROGUE CLASSIC",
        "category": "CLASSIC",
        "description": "Timeless design. Individual character.",
        "price": 75000,
        "old_price": None,
        "status": "NEW ARRIVAL",
        "image": "watch-2.jpg"
    },

    {
        "name": "ROGUE ELITE",
        "category": "PREMIUM",
        "description": "Refined presence. Unmistakable style.",
        "price": 85000,
        "old_price": 100000,
        "status": "SPECIAL OFFER",
        "image": "watch-3.jpg"
    },

    {
        "name": "ROGUE SPORT",
        "category": "SPORT",
        "description": "Made for movement. Designed to stand out.",
        "price": 95000,
        "old_price": None,
        "status": "NEW ARRIVAL",
        "image": "watch-1.jpg"
    },

    {
        "name": "ROGUE EDGE",
        "category": "MODERN",
        "description": "A bold statement of individuality.",
        "price": 65000,
        "old_price": None,
        "status": "NEW ARRIVAL",
        "image": "watch-2.jpg"
    },

    {
        "name": "ROGUE SIGNATURE",
        "category": "SIGNATURE",
        "description": "A distinctive everyday timepiece.",
        "price": 110000,
        "old_price": None,
        "status": "AVAILABLE",
        "image": "watch-3.jpg"
    }

]


# =========================================
# CREATE DATABASE AND INITIAL CONTENT
# =========================================

with app.app_context():

    db.create_all()

    if Watch.query.count() == 0:

        for watch_data in sample_watches:
            db.session.add(Watch(**watch_data))

    if AboutContent.query.count() == 0:
        db.session.add(AboutContent())

    if ContactInfo.query.count() == 0:
        db.session.add(ContactInfo())

    db.session.commit()


# =========================================
# MAKE WEBSITE CONTENT AVAILABLE TO TEMPLATES
# =========================================

@app.context_processor
def inject_website_content():

    return {
        "about_content": AboutContent.query.first(),

        "contact_info": ContactInfo.query.first(),

        "about_gallery": AboutGallery.query.order_by(
            AboutGallery.id.desc()
        ).all(),

        "announcements": Announcement.query.filter_by(
            is_active=True
        ).order_by(
            Announcement.id.desc()
        ).all()
    }


# =========================================
# HOMEPAGE
# =========================================

@app.route("/")
def home():

    latest_watches = Watch.query.order_by(
        Watch.id.desc()
    ).limit(5).all()

    return render_template(
        "index.html",
        watches=latest_watches
    )


# =========================================
# PRODUCTS PAGE
# =========================================

@app.route("/products")
def products():

    all_watches = Watch.query.order_by(
        Watch.id.desc()
    ).all()

    return render_template(
        "products.html",
        watches=all_watches
    )


# =========================================
# INDIVIDUAL PRODUCT PAGE
# =========================================

@app.route("/product/<int:watch_id>")
def product_detail(watch_id):

    watch = db.get_or_404(Watch, watch_id)

    recommended_watches = Watch.query.filter(
        Watch.id != watch_id
    ).order_by(
        Watch.id.desc()
    ).limit(2).all()

    return render_template(
        "product-detail.html",
        watch=watch,
        recommended_watches=recommended_watches
    )


# =========================================
# ABOUT PAGE
# =========================================

@app.route("/about")
def about():

    return render_template("about.html")


# =========================================
# CONTACT PAGE
# =========================================

@app.route("/contact")
def contact():

    return render_template("contact.html")


# =========================================
# RUN APPLICATION
# =========================================

if __name__ == "__main__":

    app.run(debug=True)

from urllib.parse import quote

from django.core.validators import RegexValidator
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from imagekit.models import ImageSpecField
from imagekit.processors import ResizeToFill

from .booking import validate_booking_url
from .uploads import RandomFilename, image_validators

whatsapp_validator = RegexValidator(
    r"^[1-9]\d{6,14}$",
    _("International format, digits only, no + or spaces (e.g. 23057123456)."),
)


class SingletonModel(models.Model):
    """A model with exactly one row (pk=1)."""

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        pass  # the single row is never deleted

    @classmethod
    def load(cls):
        obj, _created = cls.objects.get_or_create(pk=1)
        return obj


class SiteSettings(SingletonModel):
    site_name = models.CharField(_("site name"), max_length=100, default="Webmoris")
    tagline = models.CharField(_("tagline"), max_length=200, blank=True)
    footer_about = models.TextField(_("footer about text"), blank=True)

    announcement_enabled = models.BooleanField(_("show announcement bar"), default=False)
    announcement_text = models.CharField(_("announcement text"), max_length=200, blank=True)
    announcement_link = models.URLField(_("announcement link"), blank=True)

    offer_enabled = models.BooleanField(
        _("show launch offer"),
        default=False,
        help_text=_("Shown above the packages on the Pricing page and the Home page."),
    )
    offer_title = models.CharField(_("launch offer title"), max_length=100, blank=True)
    offer_text = models.TextField(_("launch offer text"), blank=True)

    whatsapp_number = models.CharField(
        _("WhatsApp number"), max_length=15, blank=True, validators=[whatsapp_validator]
    )
    whatsapp_message = models.CharField(
        _("WhatsApp pre-filled message"), max_length=300, blank=True
    )
    calendly_url = models.URLField(
        _("booking link (Calendly or Cal.com)"), blank=True, validators=[validate_booking_url]
    )

    contact_email = models.EmailField(_("contact email"), blank=True)
    contact_phone = models.CharField(_("contact phone"), max_length=30, blank=True)
    address = models.CharField(_("address"), max_length=255, blank=True)

    facebook_url = models.URLField("Facebook", blank=True)
    instagram_url = models.URLField("Instagram", blank=True)
    linkedin_url = models.URLField("LinkedIn", blank=True)
    tiktok_url = models.URLField("TikTok", blank=True)
    youtube_url = models.URLField("YouTube", blank=True)

    seo_title = models.CharField(_("default SEO title"), max_length=70, blank=True)
    seo_description = models.CharField(_("default meta description"), max_length=160, blank=True)
    og_image = models.ImageField(
        _("default share image"),
        upload_to=RandomFilename("seo"),
        validators=image_validators,
        blank=True,
        help_text=_("Shown when pages are shared on social media. 1200×630 px works best."),
    )

    juice_number = models.CharField(_("MCB Juice number"), max_length=30, blank=True)
    juice_account_name = models.CharField(_("Juice account name"), max_length=100, blank=True)
    juice_qr = models.ImageField(
        _("Juice QR code"),
        upload_to=RandomFilename("payments"),
        validators=image_validators,
        blank=True,
    )
    bank_details = models.TextField(
        _("bank transfer details"),
        blank=True,
        help_text=_("Bank, account name, account number, IBAN/SWIFT — shown at checkout."),
    )

    # Home hero. Blank texts fall back to the default wording (translated).
    hero_eyebrow = models.CharField(
        _("hero eyebrow"),
        max_length=120,
        blank=True,
        help_text=_("Leave blank to use the default text."),
    )
    hero_title = models.CharField(
        _("hero headline"),
        max_length=120,
        blank=True,
        help_text=_("Leave blank to use the default text."),
    )
    hero_highlight = models.CharField(
        _("hero headline, coloured end"),
        max_length=60,
        blank=True,
        help_text=_("Leave blank to use the default text."),
    )
    hero_picker_label = models.CharField(
        _("business picker label"),
        max_length=80,
        blank=True,
        help_text=_("Leave blank to use the default text."),
    )
    hero_cta_label = models.CharField(
        _("main button text"),
        max_length=40,
        blank=True,
        help_text=_("Leave blank to use the default text."),
    )
    hero_tags = models.TextField(
        _("preview tags"),
        blank=True,
        help_text=_(
            "3 short points, one per line, shown on the demo preview before a visitor picks "
            "a business type. Missing lines use the default text."
        ),
    )

    class HeroBadge(models.TextChoices):
        AUTO = "auto", _("First team member with a photo")
        CHOSEN = "chosen", _("The team member chosen below")
        OFF = "off", _("Hidden")

    hero_badge = models.CharField(
        _("team badge in the hero"),
        max_length=10,
        choices=HeroBadge.choices,
        default=HeroBadge.AUTO,
    )
    hero_badge_member = models.ForeignKey(
        "TeamMember",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("team member on the badge"),
        help_text=_("Needs a photo and must be shown on the site."),
    )
    hero_badge_text = models.CharField(
        _("badge link text"),
        max_length=60,
        blank=True,
        help_text=_("Leave blank to use the default text."),
    )

    # Home sections
    class ProjectsPosition(models.TextChoices):
        AUTO = "auto", _("Automatic: first once there are enough finished projects")
        TOP = "top", _("Right after the hero")
        AFTER_SERVICES = "after_services", _("After ready-made websites and services")

    home_projects_position = models.CharField(
        _("projects section on Home"),
        max_length=20,
        choices=ProjectsPosition.choices,
        default=ProjectsPosition.AUTO,
    )
    showcase_min_completed = models.PositiveSmallIntegerField(
        _("finished projects needed for a showcase"),
        default=3,
        help_text=_(
            'From this many finished projects, the section is called "Selected work" instead '
            'of "Work in progress" (and moves first when set to automatic).'
        ),
    )

    # "Our Work": ready-made websites and client projects on one page, one menu item.
    combine_work_menu = models.BooleanField(
        _("combine portfolio and ready-made websites"),
        default=True,
        help_text=_(
            'One "Our Work" menu item and page with two labelled sections. Untick to show '
            '"Portfolio" and "Ready-made Sites" as separate menu items.'
        ),
    )
    work_title = models.CharField(
        _("Our Work page heading"),
        max_length=120,
        blank=True,
        help_text=_("Leave blank to use the default text."),
    )
    work_intro = models.CharField(
        _("Our Work page intro"),
        max_length=240,
        blank=True,
        help_text=_("Leave blank to use the default text."),
    )

    # Promises and FAQ sections
    promises_on_home = models.BooleanField(_("show promises on Home"), default=True)
    promises_on_pricing = models.BooleanField(_("show promises on Pricing"), default=True)
    promises_on_contact = models.BooleanField(_("show promises on Contact"), default=True)
    promises_eyebrow = models.CharField(
        _("promises eyebrow"),
        max_length=60,
        blank=True,
        help_text=_("Leave blank to use the default text."),
    )
    promises_title = models.CharField(
        _("promises heading"),
        max_length=120,
        blank=True,
        help_text=_("Leave blank to use the default text."),
    )
    promises_intro = models.CharField(
        _("promises intro"),
        max_length=200,
        blank=True,
        help_text=_("Leave blank to use the default text."),
    )
    faq_eyebrow = models.CharField(
        _("FAQ eyebrow"),
        max_length=60,
        blank=True,
        help_text=_("Leave blank to use the default text."),
    )
    faq_title = models.CharField(
        _("FAQ heading"),
        max_length=120,
        blank=True,
        help_text=_("Leave blank to use the default text."),
    )

    class Meta:
        verbose_name = _("site settings")
        verbose_name_plural = _("site settings")

    def __str__(self):
        return str(self._meta.verbose_name)

    @staticmethod
    def text_or(value, default):
        """An admin text, or the default wording when it's left blank."""
        return value.strip() if value and value.strip() else default

    @property
    def hero_texts(self):
        defaults = [_("Mobile-ready"), _("English & French"), _("WhatsApp button")]
        tags = [line.strip() for line in (self.hero_tags or "").splitlines() if line.strip()]
        return {
            "eyebrow": self.text_or(
                self.hero_eyebrow, _("Web development & AI marketing · Mauritius")
            ),
            "title": self.text_or(self.hero_title, _("We build websites that")),
            "highlight": self.text_or(self.hero_highlight, _("win clients.")),
            "picker_label": self.text_or(
                self.hero_picker_label, _("See what we could build for you")
            ),
            "cta": self.text_or(self.hero_cta_label, _("Start my website")),
            # Always three: a missing line keeps the default for that position.
            "tags": [str(t) for t in (tags[:3] + defaults[len(tags[:3]) :])],
            "badge": self.text_or(self.hero_badge_text, _("Talk to me directly")),
        }

    def hero_badge_person(self):
        """The team member shown on the hero badge, or None."""
        if self.hero_badge == self.HeroBadge.OFF:
            return None
        team = TeamMember.objects.filter(is_active=True).exclude(photo="")
        if self.hero_badge == self.HeroBadge.CHOSEN:
            return team.filter(pk=self.hero_badge_member_id).first()
        return team.first()

    def whatsapp_link_for(self, message=None):
        """Click-to-chat link with ``message`` (or the default message) pre-filled."""
        if not self.whatsapp_number:
            return ""
        link = f"https://wa.me/{self.whatsapp_number}"
        text = message or self.whatsapp_message
        return f"{link}?text={quote(text)}" if text else link

    @property
    def whatsapp_link(self):
        return self.whatsapp_link_for()

    @property
    def social_links(self):
        links = [
            ("Facebook", self.facebook_url),
            ("Instagram", self.instagram_url),
            ("LinkedIn", self.linkedin_url),
            ("TikTok", self.tiktok_url),
            ("YouTube", self.youtube_url),
        ]
        return [(name, url) for name, url in links if url]


class AboutPage(SingletonModel):
    """Editable copy for the About page (one row)."""

    story_title = models.CharField(_("story heading"), max_length=120, blank=True)
    story = models.TextField(_("our story"), blank=True)
    mission = models.TextField(_("mission"), blank=True)
    values = models.TextField(
        _("values"), blank=True, help_text=_("One per line, as “Title: description”.")
    )
    tools = models.CharField(
        _("tools & technologies"), max_length=300, blank=True, help_text=_("Comma-separated.")
    )

    class Meta:
        verbose_name = _("about page")
        verbose_name_plural = _("about page")

    def __str__(self):
        return str(self._meta.verbose_name)

    @property
    def values_list(self):
        """[(title, description), ...] parsed from "Title: description" lines."""
        pairs = []
        for line in self.values.splitlines():
            title, _sep, description = line.partition(":")
            if title.strip():
                pairs.append((title.strip(), description.strip()))
        return pairs

    @property
    def tools_list(self):
        return [tool.strip() for tool in self.tools.split(",") if tool.strip()]


class TeamMember(models.Model):
    name = models.CharField(_("name"), max_length=100)
    role = models.CharField(_("role"), max_length=100)
    bio = models.TextField(_("short bio"), blank=True)
    photo = models.ImageField(
        _("photo"), upload_to=RandomFilename("team"), validators=image_validators, blank=True
    )
    # Portraits are cropped from the top, so tall photos keep the head and lose the waist.
    photo_square = ImageSpecField(
        source="photo",
        processors=[ResizeToFill(600, 600, anchor="t")],
        format="WEBP",
        options={"quality": 82},
    )
    # Small round avatar (home hero badge); twice the display size for sharp screens.
    photo_thumb = ImageSpecField(
        source="photo",
        processors=[ResizeToFill(112, 112, anchor="t")],
        format="WEBP",
        options={"quality": 82},
    )
    linkedin_url = models.URLField("LinkedIn", blank=True)
    is_active = models.BooleanField(_("show on site"), default=True)
    order = models.PositiveSmallIntegerField(_("order"), default=0)

    class Meta:
        ordering = ["order", "name"]
        verbose_name = _("team member")
        verbose_name_plural = _("team members")

    def __str__(self):
        return self.name

    @property
    def initials(self):
        return "".join(part[0] for part in self.name.split()[:2]).upper()


class ProcessStep(models.Model):
    """A step of the agency process, shown on Home and About."""

    title = models.CharField(_("title"), max_length=60)
    description = models.CharField(_("description"), max_length=240)
    order = models.PositiveSmallIntegerField(_("order"), default=0)

    class Meta:
        ordering = ["order", "pk"]
        verbose_name = _("process step")
        verbose_name_plural = _("process steps")

    def __str__(self):
        return self.title


class TrustPromise(models.Model):
    """A short commitment ("Fixed quote before we start"), shown on Home, Pricing and Contact."""

    class Icon(models.TextChoices):
        CHECK = "check", _("Tick")
        SHIELD = "shield", _("Shield")
        KEY = "key", _("Key")
        WALLET = "wallet", _("Wallet")
        CLOCK = "clock", _("Clock")
        CHAT = "chat", _("Chat")
        REFRESH = "refresh", _("Refresh")
        ROCKET = "rocket", _("Rocket")

    icon = models.CharField(_("icon"), max_length=20, choices=Icon.choices, default=Icon.CHECK)
    title = models.CharField(_("title"), max_length=80)
    text = models.CharField(_("text"), max_length=220)
    is_active = models.BooleanField(_("show on the site"), default=True)
    order = models.PositiveSmallIntegerField(_("order"), default=0)

    class Meta:
        ordering = ["order", "pk"]
        verbose_name = _("promise")
        verbose_name_plural = _("promises")

    def __str__(self):
        return self.title


class FAQ(models.Model):
    """A general question, shown on the Pricing and/or Contact page (services have their own)."""

    question = models.CharField(_("question"), max_length=200)
    answer = models.TextField(_("answer"), help_text=_("Plain text. Blank lines start paragraphs."))
    on_pricing = models.BooleanField(_("show on Pricing"), default=True)
    on_contact = models.BooleanField(_("show on Contact"), default=False)
    is_active = models.BooleanField(_("show on the site"), default=True)
    order = models.PositiveSmallIntegerField(_("order"), default=0)

    class Meta:
        ordering = ["order", "pk"]
        verbose_name = _("FAQ")
        verbose_name_plural = _("FAQs")

    def __str__(self):
        return self.question


class LegalPage(models.Model):
    class Kind(models.TextChoices):
        PRIVACY = "privacy", _("Privacy Policy")
        TERMS = "terms", _("Terms & Conditions")

    kind = models.CharField(_("page"), max_length=20, choices=Kind.choices, unique=True)
    title = models.CharField(_("title"), max_length=120)
    body = models.TextField(
        _("content"),
        help_text=_(
            "Plain text. Blank lines start paragraphs. Start a line with “## ” for a heading "
            "and with “- ” for a bullet point."
        ),
    )
    updated_at = models.DateTimeField(_("last updated"), auto_now=True)

    class Meta:
        ordering = ["kind"]
        verbose_name = _("legal page")
        verbose_name_plural = _("legal pages")

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse(f"core:{self.kind}")


class HeroBusiness(models.Model):
    """A business type visitors can pick in the home hero ("See what we could build for you")."""

    label = models.CharField(_("label"), max_length=40, help_text=_("E.g. “Restaurant”."))
    slug = models.SlugField(_("slug"), max_length=40, unique=True)
    features = models.TextField(
        _("typical features"),
        help_text=_(
            "One per line, e.g. “Table booking”. The first three float around the preview."
        ),
    )
    package = models.ForeignKey(
        "pricing.Package",
        verbose_name=_("package"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text=_("Its “From” price is shown when this business type is picked."),
    )
    template = models.ForeignKey(
        "readymade.WebsiteTemplate",
        verbose_name=_("ready-made demo"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text=_("Shown in the preview window."),
    )
    project_type = models.CharField(
        _("project type in the brief"),
        max_length=20,
        default="website",
        help_text=_("Pre-ticked in the project brief when “Start my website” is clicked."),
    )
    is_active = models.BooleanField(_("show on site"), default=True)
    order = models.PositiveSmallIntegerField(_("order"), default=0)

    class Meta:
        ordering = ["order", "pk"]
        verbose_name = _("hero business type")
        verbose_name_plural = _("hero business types")

    def __str__(self):
        return self.label

    @property
    def feature_list(self):
        return [line.strip() for line in self.features.splitlines() if line.strip()]

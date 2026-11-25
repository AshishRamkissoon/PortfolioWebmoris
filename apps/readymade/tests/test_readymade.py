import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from apps.core.placeholders import placeholder_image
from apps.readymade.models import TemplateImage, TemplateIndustry, WebsiteTemplate

pytestmark = pytest.mark.django_db

LIST = "/en/ready-made-websites/"


@pytest.fixture
def industry():
    return TemplateIndustry.objects.create(name="Tourism", slug="tourism")


def make_template(industry, **kwargs):
    count = WebsiteTemplate.objects.count()
    defaults = {
        "name": f"Template {count}",
        "slug": f"template-{count}",
        "short_description": "A template.",
        "cover_image": placeholder_image("t", size=(80, 60)),
        "is_published": True,
    }
    return WebsiteTemplate.objects.create(industry=industry, **{**defaults, **kwargs})


def test_list_shows_published_only(client, industry):
    make_template(industry, name="Visible")
    make_template(industry, name="Draft", is_published=False)
    content = client.get(LIST).content.decode()
    assert "Visible" in content
    assert "Draft" not in content


def test_filter_by_industry_with_htmx(client, industry):
    other = TemplateIndustry.objects.create(name="Restaurant", slug="restaurant")
    make_template(industry, name="Island tours")
    make_template(other, name="Bistro")
    response = client.get(
        f"{LIST}?industry=restaurant", headers={"HX-Request": "true", "HX-Target": "template-grid"}
    )
    content = response.content.decode()
    assert "<html" not in content
    assert "Bistro" in content and "Island tours" not in content
    assert "HX-Request" in response["Vary"]


def test_prices_and_status(client, industry):
    make_template(industry, name="Priced", starting_price=25000)
    make_template(industry, name="Soon", status=WebsiteTemplate.Status.COMING_SOON)
    content = client.get(LIST).content.decode()
    assert "From <strong>MUR 25,000</strong>" in content
    # Templates without a price show none at all.
    assert "Price on request" not in content
    assert content.count("From <strong>") == 1
    assert "Coming soon" in content


def test_french_price_formatting(client, industry):
    make_template(industry, starting_price=25000, currency="EUR")
    assert "EUR 25" in client.get("/fr/ready-made-websites/").content.decode()


def test_detail_page(client, industry):
    template = make_template(
        industry,
        demo_url="https://demo.example.com",
        features="Booking form\nGallery",
        pages="Home\nContact",
        video_url="https://youtu.be/dQw4w9WgXcQ",
    )
    TemplateImage.objects.create(template=template, image=placeholder_image("s", size=(80, 60)))
    content = client.get(template.get_absolute_url()).content.decode()
    for text in [
        "Booking form",
        "Contact",
        "data-lightbox-item",
        "youtube-nocookie.com/embed/",
        'href="https://demo.example.com" target="_blank" rel="noopener noreferrer"',
        "Customise this website",
    ]:
        assert text in content, text


def test_coming_soon_detail_offers_notification(client, industry):
    template = make_template(industry, status=WebsiteTemplate.Status.COMING_SOON)
    assert "Notify me when it" in client.get(template.get_absolute_url()).content.decode()


def test_unpublished_detail_is_404(client, industry):
    template = make_template(industry, is_published=False)
    assert client.get(template.get_absolute_url()).status_code == 404


def test_other_templates_exclude_current(client, industry):
    template = make_template(industry)
    other = make_template(industry)
    make_template(industry, is_published=False)
    assert list(client.get(template.get_absolute_url()).context["other_templates"]) == [other]


def test_video_link_must_be_youtube_or_vimeo(industry):
    template = make_template(industry, video_url="https://example.com/v.mp4")
    with pytest.raises(ValidationError):
        template.full_clean()


def test_negative_price_rejected(industry):
    template = make_template(industry, starting_price=-1)
    with pytest.raises(ValidationError):
        template.full_clean()


def test_template_admin(client, industry):
    admin = get_user_model().objects.create_superuser("o", "o@example.com", "pw-123456789")
    client.force_login(admin)
    template = make_template(industry)
    base = f"/{settings.ADMIN_URL}readymade/websitetemplate/"
    for url in [base, f"{base}add/", f"{base}{template.pk}/change/"]:
        assert client.get(url).status_code == 200, url


def test_live_demo_badge_only_when_demo_exists(client, industry):
    make_template(industry, name="With demo", demo_url="https://tours.demo.example.com")
    make_template(industry, name="No demo")
    content = client.get(LIST).content.decode()
    assert content.count('class="status-badge static is-demo"') == 1


def test_seed_uses_demo_screenshots_when_available():
    from apps.readymade.demo import SCREENS, seed_readymade

    seed_readymade()
    explorer = WebsiteTemplate.objects.get(slug="island-explorer")
    assert explorer.cover_image.name.endswith(".jpg")
    assert explorer.images.count() == len(SCREENS["island-explorer"])
    assert explorer.images.first().caption_fr
    drive = WebsiteTemplate.objects.get(slug="drive-moris")
    assert drive.images.count() == len(SCREENS["drive-moris"])
    bistro = WebsiteTemplate.objects.get(slug="lagon-bistro")
    assert bistro.cover_image.name.endswith(".jpg")
    assert bistro.images.count() == len(SCREENS["lagon-bistro"])
    assert WebsiteTemplate.objects.get(slug="villa-select").images.count() == len(
        SCREENS["villa-select"]
    )
    # Every template now has a built demo with real screenshots.
    assert all(t.cover_image.name.endswith(".jpg") for t in WebsiteTemplate.objects.all())
    assert WebsiteTemplate.objects.get(slug="eco-lodge").images.count() == len(SCREENS["eco-lodge"])


def test_templates_without_price_offer_a_price_enquiry(client, industry):
    template = make_template(industry, name="NoPrice")
    url = f"/en/contact/ready-made/{template.slug}/?ask=price"
    assert url in client.get(LIST).content.decode()
    assert url in client.get(template.get_absolute_url()).content.decode()
    form = client.get(url).content.decode()
    assert "Could you send me the price for the" in form


def test_priced_templates_have_no_price_enquiry_link(client, industry):
    make_template(industry, name="Priced", starting_price=25000)
    assert "?ask=price" not in client.get(LIST).content.decode()


# --- Demo badge API (read by the live demos) ---------------------------------------------


def test_demo_badge_api_gives_price_and_whatsapp_from_admin(client):
    from decimal import Decimal
    from urllib.parse import unquote

    from apps.core.models import SiteSettings

    site_settings = SiteSettings.load()
    site_settings.whatsapp_number = "23050000000"
    site_settings.save()
    template = make_template(
        TemplateIndustry.objects.create(name="Food", slug="food"),
        name="Bistro",
        slug="bistro",
        starting_price=Decimal("20000"),
    )
    response = client.get(f"/api/demo-badge/{template.slug}/")
    assert response.status_code == 200
    assert response["Access-Control-Allow-Origin"] == "*"
    assert "Set-Cookie" not in response.headers
    data = response.json()
    assert data["price"] == {"en": "MUR 20,000", "fr": "MUR 20 000"}
    assert data["whatsapp"]["en"].startswith("https://wa.me/23050000000?text=Hi%20Webmoris")
    assert "Bonjour Webmoris" in unquote(data["whatsapp"]["fr"])


def test_demo_badge_api_without_price_or_number(client):
    from apps.core.models import SiteSettings

    site_settings = SiteSettings.load()
    site_settings.whatsapp_number = ""
    site_settings.save()
    template = make_template(TemplateIndustry.objects.create(name="Food", slug="food"))
    assert client.get(f"/api/demo-badge/{template.slug}/").json() == {
        "price": None,
        "whatsapp": None,
    }


def test_demo_badge_api_hides_unpublished_templates(client):
    template = make_template(
        TemplateIndustry.objects.create(name="Food", slug="food"), is_published=False
    )
    assert client.get(f"/api/demo-badge/{template.slug}/").status_code == 404
    assert client.post(f"/api/demo-badge/{template.slug}/").status_code in (403, 405)


def test_card_has_whatsapp_button_about_that_website(client, industry):
    from urllib.parse import unquote

    from apps.core.models import SiteSettings

    make_template(industry, name="Bistro", slug="bistro")
    assert "Ask about Bistro on WhatsApp" not in client.get(LIST).content.decode()

    site_settings = SiteSettings.load()
    site_settings.whatsapp_number = "23050000000"
    site_settings.save()
    content = unquote(client.get(LIST).content.decode())
    assert "Ask about Bistro on WhatsApp" in content
    assert "https://wa.me/23050000000?text=Hi Webmoris" in content
    assert "interested in the Bistro website" in content
    assert 'rel="noopener noreferrer"' in content
    french = unquote(client.get("/fr/ready-made-websites/").content.decode())
    assert "Bonjour Webmoris ! Le site Bistro m" in french
    assert "Demander des infos sur Bistro par WhatsApp" in french


def test_status_badge_is_translated(client, industry):
    make_template(industry, name="Bistro", slug="bistro")
    assert "Disponible" in client.get("/fr/ready-made-websites/").content.decode()

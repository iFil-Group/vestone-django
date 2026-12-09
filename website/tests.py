from datetime import date, timedelta

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from cms.models import (
    FormSubmission,
    FormWidget,
    HeroSlide,
    JobApplication,
    JobOpening,
    LegalDocument,
    Product,
    ProductAttribute,
    ProductAttributeAssignment,
    ProductAttributeOption,
    ProductColorImage,
    ProductGalleryImage,
    ProductPackshotImage,
    ProductGroup,
    ProductPin,
    ProductTechPack,
    ProductTechRow,
    PromotionSlide,
    SalesPoint,
    Tip,
    TipGalleryImage,
    DownloadCategory,
    DownloadItem,
    SurfaceColorEntry,
    SurfaceItem,
    SurfaceType,
)
from cms.services import (
    category_products,
    get_download_items,
    get_product,
    get_promotion_slides,
    get_related_products,
    get_sales_points,
    resolve_product,
    get_surface_color,
    get_surface_groups,
    get_tip,
)


class PromotionSlideTests(TestCase):
    def test_only_current_slides_are_returned(self):
        now = timezone.now()
        PromotionSlide.objects.create(text="Aktywny", is_active=True)
        PromotionSlide.objects.create(
            text="Przyszły", is_active=True, active_from=now + timedelta(days=1)
        )
        PromotionSlide.objects.create(
            text="Zakończony", is_active=True, active_until=now - timedelta(days=1)
        )
        self.assertEqual([item["text"] for item in get_promotion_slides()], ["Aktywny"])

    def test_three_lines_from_one_slide(self):
        PromotionSlide.objects.create(text="Raz\nDwa\nTrzy\nCztery", is_active=True)
        self.assertEqual(
            [item["text"] for item in get_promotion_slides()],
            ["Raz", "Dwa", "Trzy"],
        )


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    SITE_ACCESS_ENABLED=False,
)
class FormWidgetTests(TestCase):
    def setUp(self):
        self.widget = FormWidget.objects.create(
            slug="probka",
            title="Zamów próbkę",
            recipient_email="test@example.com",
            consent_text="Wyrażam zgodę.",
        )
        self.url = reverse("form_widget", kwargs={"slug": self.widget.slug})
        self.data = {
            "first_name": "Jan",
            "last_name": "Kowalski",
            "street": "Testowa",
            "house_number": "1",
            "postal_code": "00-001",
            "city": "Warszawa",
            "company": "",
        }

    def test_consent_is_required(self):
        response = self.client.post(self.url, self.data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(FormSubmission.objects.count(), 0)

    def test_valid_submission_is_saved_and_emailed(self):
        response = self.client.post(self.url, {**self.data, "consent": "on"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Dziękujemy")
        self.assertEqual(FormSubmission.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["test@example.com"])

    def test_missing_fields_show_warnings(self):
        response = self.client.post(self.url, {"consent": "on"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Podaj imię.")
        self.assertContains(response, "Podaj nazwisko.")
        self.assertEqual(FormSubmission.objects.count(), 0)

    def test_catalog_page_is_available(self):
        FormWidget.objects.create(
            slug="zamow-katalog",
            title="Zamów katalog",
            recipient_email="katalog@example.com",
            consent_text="Wyrażam zgodę.",
            is_active=True,
        )
        response = self.client.get("/zamow-katalog/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Imię*")
        self.assertContains(response, "Zamów")


class ProductExtensionsTests(TestCase):
    def setUp(self):
        self.group = ProductGroup.objects.create(title="Płyty", slug="plyty")
        self.product = Product.objects.create(
            group=self.group,
            title="Produkt A",
            slug="produkt-a",
            image="products/a.jpg",
            show_main_image=False,
            show_packshot=True,
            packshot_columns=3,
        )
        ProductPackshotImage.objects.create(
            product=self.product,
            image="products/packshot.jpg",
            caption="Wariant jasny",
            sort_order=0,
        )

    def test_gallery_image_has_own_pins(self):
        gallery = ProductGalleryImage.objects.create(
            product=self.product,
            image="products/gallery.jpg",
            alt="Detal",
            pins_enabled=True,
        )
        ProductPin.objects.create(
            product=self.product, gallery_image=gallery, x=25, y=75, text="Detal pinu"
        )
        data = get_product("plyty", "produkt-a")
        self.assertFalse(data["show_main_image"])
        self.assertTrue(data["show_packshot"])
        self.assertEqual(data["packshot_columns"], 3)
        self.assertEqual(data["packshots"][0]["caption"], "Wariant jasny")
        self.assertEqual(data["gallery"][0]["pins"][0]["text"], "Detal pinu")
        self.assertEqual(data["card_type"], "standard")

        gallery.pins_enabled = False
        gallery.save(update_fields=["pins_enabled"])
        data = get_product("plyty", "produkt-a")
        self.assertEqual(data["gallery"][0]["pins"], [])

    def test_selected_related_products_are_preferred(self):
        related = Product.objects.create(
            group=self.group, title="Produkt B", slug="produkt-b", image="products/b.jpg"
        )
        self.product.related_products.add(related)
        result = get_related_products(product=self.product)
        self.assertEqual([item["slug"] for item in result], ["produkt-b"])

    def test_related_products_stay_empty_without_selection(self):
        Product.objects.create(
            group=self.group, title="Produkt B", slug="produkt-b", image="products/b.jpg"
        )
        self.assertEqual(get_related_products(product=self.product), [])

    def test_related_section_can_be_hidden(self):
        related = Product.objects.create(
            group=self.group, title="Produkt B", slug="produkt-b", image="products/b.jpg"
        )
        self.product.related_products.add(related)
        self.product.show_related_products = False
        self.product.save(update_fields=["show_related_products"])
        self.assertEqual(get_related_products(product=self.product), [])

    @override_settings(SITE_ACCESS_ENABLED=False)
    def test_legacy_slug_resolves_to_new_address(self):
        self.product.slug = "produkt-a-nowy"
        self.product.save()
        data, canonical = resolve_product("plyty", "produkt-a")
        self.assertEqual(data["slug"], "produkt-a-nowy")
        self.assertEqual(canonical, "produkt-a-nowy")
        response = self.client.get("/produkty/plyty/produkt-a/")
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], "/produkty/plyty/produkt-a-nowy/")

    def test_colors_and_aligned_tech_table(self):
        ProductColorImage.objects.create(
            product=self.product,
            image="products/color.jpg",
            caption="Grafit",
            sort_order=0,
        )
        first = ProductTechPack.objects.create(product=self.product, name="Musso", sort_order=0)
        ProductTechRow.objects.create(pack=first, label="Grubość", value="6 cm", sort_order=0)
        ProductTechRow.objects.create(pack=first, label="Nośność", value="osobowe", icon_preset="load", sort_order=1)
        second = ProductTechPack.objects.create(product=self.product, name="Vesio", sort_order=1)
        ProductTechRow.objects.create(pack=second, label="Grubość", value="8 cm", sort_order=0)
        data = get_product("plyty", "produkt-a")
        self.assertEqual(data["colors"][0]["caption"], "Grafit")
        self.assertEqual(data["tech_table"]["names"], ["Musso", "Vesio"])
        load_row = next(row for row in data["tech_table"]["rows"] if row["label"] == "Nośność")
        self.assertEqual(load_row["icon"], "load")
        self.assertEqual(load_row["values"], ["osobowe", ""])


class CategoryAssignmentTests(TestCase):
    def test_empty_category_does_not_show_dummy_test_product(self):
        ProductGroup.objects.create(title="Beton towarowy", slug="beton-towarowy", is_active=True)
        self.assertEqual(category_products("beton-towarowy"), [])
        self.assertIsNone(get_product("beton-towarowy", "testowy-produkt"))


class SurfaceCatalogTests(TestCase):
    def test_surface_groups_nest_colors(self):
        surface_type = SurfaceType.objects.get(slug="top-arte")
        SurfaceItem.objects.create(
            title="Opal",
            slug="opal",
            surface_type=surface_type,
        )
        groups = get_surface_groups()
        top = next(group for group in groups if group["slug"] == "top-arte")
        self.assertEqual(top["name"], "TOP ARTE")
        self.assertEqual([item["title"] for item in top["items"]], ["Opal"])

    def test_color_page_uses_manual_entries_not_products(self):
        surface_type = SurfaceType.objects.get(slug="top-arte")
        item = SurfaceItem.objects.create(
            title="Onyx",
            slug="onyx",
            surface_type=surface_type,
        )
        group = ProductGroup.objects.create(title="Płyty", slug="plyty-onyx")
        product = Product.objects.create(
            group=group, title="Produkt Onyx", slug="produkt-onyx", is_active=True
        )
        attribute = ProductAttribute.objects.create(name="KOLOR", slug="kolor")
        option = ProductAttributeOption.objects.create(attribute=attribute, value="Onyx")
        ProductAttributeAssignment.objects.create(product=product, option=option)

        empty = get_surface_color("onyx")
        self.assertEqual(empty["products"], [])

        SurfaceColorEntry.objects.create(
            surface_item=item,
            name="Płyta tarasowa",
            url="/produkty/plyty-tarasowe/plyta/",
            surface_type=surface_type,
            sort_order=0,
        )
        filled = get_surface_color("onyx")
        self.assertEqual([entry["label"] for entry in filled["products"]], ["Płyta tarasowa"])
        self.assertEqual(filled["products"][0]["surface_name"], "TOP ARTE")
        self.assertEqual(filled["products"][0]["url"], "/produkty/plyty-tarasowe/plyta/")


class ContentModuleTests(TestCase):
    def test_tip_gallery_is_exposed_to_article_view(self):
        tip = Tip.objects.create(
            title="Porada", slug="porada", published_at=date.today(), is_published=True
        )
        TipGalleryImage.objects.create(
            article=tip, image="articles/gallery.jpg", layout="half"
        )
        data = get_tip("porada")
        self.assertEqual(data["gallery"][0]["layout"], "half")

    def test_download_number_is_exposed(self):
        category = DownloadCategory.objects.create(label="Katalogi", slug="katalogi")
        DownloadItem.objects.create(
            category=category,
            title="Katalog",
            file_number="KAT-01",
            file="downloads/katalog.pdf",
        )
        item = next(item for item in get_download_items() if item["title"] == "Katalog")
        self.assertEqual(item["file_number"], "KAT-01")

    @override_settings(SITE_ACCESS_ENABLED=False)
    def test_legal_document_content_is_rendered(self):
        document = LegalDocument.objects.get(slug="polityka-prywatnosci")
        document.body = "<p>Treść dokumentu</p>"
        document.save()
        response = self.client.get("/dokumenty/polityka-prywatnosci/")
        self.assertContains(response, "Treść dokumentu")


@override_settings(SITE_ACCESS_ENABLED=False)
class HomePageDisplayTests(TestCase):
    def test_home_has_no_hero_arrows(self):
        HeroSlide.objects.create(title="Slajd", lead="Lead", is_active=True)
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "home-hero__arrow")
        self.assertContains(response, "home-hero__dots")
        self.assertNotContains(response, "home-contact__bg")
        self.assertNotContains(response, 'class="home-contact"')

    def test_image_only_slide_hides_overlay(self):
        HeroSlide.objects.create(title="", lead="", is_active=True)
        response = self.client.get("/")
        self.assertNotContains(response, "home-hero__overlay")


@override_settings(SITE_ACCESS_ENABLED=False)
class WhereToBuyFiltersTests(TestCase):
    def test_filters_match_product_category_look(self):
        response = self.client.get("/gdzie-kupic/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "product-filters")
        self.assertContains(response, "product-filters__select")
        self.assertNotContains(response, "where-buy__filters")
        self.assertNotContains(response, "page-hero")


@override_settings(SITE_ACCESS_ENABLED=False, LANGUAGE_CODE="pl")
class WhereToBuyMapCoordTests(TestCase):
    def test_coordinates_keep_dot_decimal_in_html(self):
        SalesPoint.objects.create(
            name="A.K. KONESER",
            address="ul. Testowa 1",
            city="Koło",
            latitude="52.180430",
            longitude="18.634240",
            is_active=True,
        )
        payload = get_sales_points()[0]
        self.assertEqual(payload["lat"], "52.180430")
        self.assertEqual(payload["lng"], "18.634240")
        response = self.client.get("/gdzie-kupic/")
        self.assertContains(response, 'data-lat="52.180430"')
        self.assertContains(response, 'data-lng="18.634240"')
        self.assertNotContains(response, 'data-lat="52,')


@override_settings(SITE_ACCESS_ENABLED=False)
class ProductContactSectionTests(TestCase):
    def test_product_page_has_homepage_map_and_footer_contact(self):
        group = ProductGroup.objects.create(title="Płyty", slug="plyty-e2e")
        Product.objects.create(group=group, title="E2E", slug="e2e", is_active=True)
        response = self.client.get("/produkty/plyty-e2e/e2e/")
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'action="#"')
        self.assertNotContains(response, "Wyślij wiadomość")
        self.assertNotContains(response, 'class="home-contact"')
        self.assertContains(response, "Gdzie kupić")
        self.assertContains(response, "home-map")
        self.assertContains(response, "Kontakt")


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    SITE_ACCESS_ENABLED=False,
)
class JobApplicationTests(TestCase):
    def test_valid_application_is_saved(self):
        job = JobOpening.objects.create(
            slug="e2e-job",
            title="Tester",
            is_active=True,
        )
        cv = SimpleUploadedFile("cv.pdf", b"%PDF-1.4 test", content_type="application/pdf")
        response = self.client.post(
            "/o-nas/praca-i-kariera/",
            {
                "job": str(job.pk),
                "name": "Jan Testowy",
                "email": "e2e@example.com",
                "phone": "500000000",
                "cv": cv,
                "consent": "on",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(JobApplication.objects.filter(email="e2e@example.com").exists())
        self.assertEqual(len(mail.outbox), 1)


@override_settings(SITE_ACCESS_ENABLED=False)
class SalesPointSortTests(TestCase):
    def test_sort_is_case_insensitive(self):
        SalesPoint.objects.create(
            name="Beta Market",
            sort_name="Beta Market",
            address="Ulica 1",
            is_active=True,
        )
        SalesPoint.objects.create(
            name="alfa bruki",
            sort_name="alfa bruki",
            address="Ulica 2",
            is_active=True,
        )
        names = [point["name"] for point in get_sales_points()]
        self.assertEqual(names, ["alfa bruki", "Beta Market"])


@override_settings(SITE_ACCESS_ENABLED=False)
class SingleProductCategoryTests(TestCase):
    def test_category_with_one_product_redirects_to_product(self):
        group = ProductGroup.objects.create(
            title="Piasek test", slug="piasek-test", is_active=True
        )
        Product.objects.create(
            group=group, title="Piasek", slug="piasek", is_active=True
        )
        response = self.client.get("/produkty/piasek-test/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/produkty/piasek-test/piasek/")

    def test_disabled_shortcut_keeps_category_listing(self):
        group = ProductGroup.objects.create(
            title="Piasek test",
            slug="piasek-off",
            is_active=True,
            open_single_product=False,
        )
        Product.objects.create(
            group=group, title="Piasek", slug="piasek", is_active=True
        )
        response = self.client.get("/produkty/piasek-off/")
        self.assertEqual(response.status_code, 200)


@override_settings(SITE_ACCESS_ENABLED=False)
class CookieBarTests(TestCase):
    def test_cookie_bar_is_rendered_with_privacy_link(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "data-cookie-bar")
        self.assertContains(response, "/dokumenty/polityka-prywatnosci/")
        self.assertContains(response, "Akceptuję")

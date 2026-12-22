from django import forms
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.db.models import Q
from django.forms import inlineformset_factory
from django.utils.text import slugify

from .models import (
    ContentBlock,
    DownloadCategory,
    DownloadItem,
    EmailSettings,
    FloatingPromotion,
    FormWidget,
    HeroSlide,
    JobOpening,
    LegalDocument,
    NewsPost,
    NewsGalleryImage,
    Product,
    ProductAttribute,
    ProductAttributeAssignment,
    ProductAttributeOption,
    ProductColorImage,
    ProductGalleryImage,
    ProductGroup,
    ProductPackshotImage,
    ProductPin,
    PromotionSlide,
    Review,
    SalesPoint,
    SiteSettings,
    SurfaceCategory,
    SurfaceColorEntry,
    SurfaceItem,
    SurfaceType,
    Tip,
    TipGalleryImage,
)
from .widgets import CMSClearableFileInput, CMSFileInput, RichTextWidget


class EmailAuthenticationForm(AuthenticationForm):
    username = forms.EmailField(
        label="E-mail",
        widget=forms.EmailInput(
            attrs={
                "autocomplete": "email",
                "autofocus": True,
            }
        ),
    )
    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "Nieprawidłowy e-mail lub hasło. Spróbuj ponownie.",
    }

    def clean(self):
        email = self.cleaned_data.get("username")
        password = self.cleaned_data.get("password")

        if email is not None and password:
            user_model = get_user_model()
            user = user_model.objects.filter(email__iexact=email).first()
            if user is None:
                raise self.get_invalid_login_error()

            self.user_cache = authenticate(
                self.request,
                username=user.get_username(),
                password=password,
            )
            if self.user_cache is None:
                raise self.get_invalid_login_error()
            self.confirm_login_allowed(self.user_cache)

        return self.cleaned_data


class StyledModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.HiddenInput):
                continue
            if isinstance(widget, forms.ClearableFileInput):
                field.widget = CMSClearableFileInput(attrs=widget.attrs)
            elif isinstance(widget, forms.FileInput):
                field.widget = CMSFileInput(attrs=widget.attrs)
            elif isinstance(widget, forms.CheckboxInput):
                field.widget.attrs.setdefault("class", "cms-checkbox")
            elif isinstance(widget, forms.Textarea):
                field.widget = RichTextWidget(attrs=widget.attrs)
            elif isinstance(widget, forms.RadioSelect):
                continue
            elif isinstance(widget, forms.Select):
                field.widget.attrs.setdefault("class", "cms-select")
            else:
                field.widget.attrs.setdefault("class", "cms-input")


class SiteSettingsForm(StyledModelForm):
    class Meta:
        model = SiteSettings
        fields = (
            "phone",
            "email",
            "infoline",
            "address",
            "footer_tagline",
            "commercial_label",
            "commercial_phone",
        )


class EmailSettingsForm(StyledModelForm):
    smtp_password_input = forms.CharField(
        label="Hasło SMTP",
        required=False,
        widget=forms.PasswordInput(render_value=False, attrs={"class": "cms-input", "autocomplete": "new-password"}),
        help_text="Pozostaw puste, aby zachować obecne hasło.",
    )

    class Meta:
        model = EmailSettings
        fields = (
            "smtp_host",
            "smtp_port",
            "smtp_username",
            "smtp_use_tls",
            "default_from_email",
            "default_notification_email",
        )

    def save(self, commit=True):
        instance = super().save(commit=False)
        password = self.cleaned_data.get("smtp_password_input", "")
        if password:
            instance.smtp_password = password
        if commit:
            instance.save()
        return instance


class ContentBlockForm(StyledModelForm):
    class Meta:
        model = ContentBlock
        fields = (
            "key",
            "group",
            "label",
            "title",
            "subtitle",
            "body",
            "body_extra",
            "image",
            "button_label",
            "button_url",
            "is_active",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["key"].help_text = (
            "Strona główna: blok z grupy „Strona główna” pojawia się jako sekcja na stronie głównej "
            "(kolejność strzałkami na liście). Znane klucze (np. home-products-lead) mają dedykowany układ; "
            "pozostałe — sekcja uniwersalna. "
            "O nas: blok z grupy „O nas” to kolejna sekcja na /o-nas/, nie nowy adres URL. "
            "Osobne podstrony to Dla mediów, Warunki gwarancji i Praca i kariera."
        )
        self.fields["image"].help_text = (
            "Zdjęcie wyświetlane na podstronie (m.in. O nas, Dla mediów). "
            "Po wgraniu zapisz blok, żeby pojawiło się na stronie."
        )
        self.fields["image"].widget.attrs.setdefault("accept", "image/*")

    def clean_body(self):
        from cms.richtext import normalize_richtext_html

        return normalize_richtext_html(self.cleaned_data.get("body"))

    def clean_body_extra(self):
        from cms.richtext import normalize_richtext_html

        return normalize_richtext_html(self.cleaned_data.get("body_extra"))

    def save(self, commit=True):
        instance = super().save(commit=False)
        if instance.pk is None:
            from django.db.models import Max

            from .models import ContentBlock

            current_max = (
                ContentBlock.objects.filter(group=instance.group).aggregate(
                    maximum=Max("sort_order")
                )["maximum"]
                or 0
            )
            instance.sort_order = current_max + 1
        if commit:
            instance.save()
        return instance


class HeroSlideForm(StyledModelForm):
    class Meta:
        model = HeroSlide
        fields = (
            "title", "lead", "media_type", "image", "mobile_image", "video",
            "video_url", "button_label", "button_url", "sort_order", "is_active",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["image"].widget.attrs.setdefault("accept", "image/*")
        self.fields["mobile_image"].widget.attrs.setdefault("accept", "image/*")
        self.fields["image"].widget.attrs["data_hint"] = "JPG, PNG, WEBP"
        self.fields["mobile_image"].widget.attrs["data_hint"] = "JPG, PNG, WEBP"
        self.fields["image"].help_text = (
            "Zdjęcie desktop: 1920×1080 px (16:9). Plik nie jest przeskalowywany — "
            "slider wycina kadr cover w proporcji 16:9."
        )
        self.fields["mobile_image"].help_text = (
            "Zdjęcie mobile: 768×1024 px (pion 3:4). Osobny plik na telefon; "
            "jeśli puste, na mobile idzie zdjęcie desktop."
        )
        self.fields["video"].widget.attrs.setdefault("accept", "video/mp4,video/webm")
        self.fields["video"].help_text = (
            "MP4 (H.264) albo WebM, do ok. 120 MB, najlepiej 1920×1080, dźwięk zbędny "
            "(film odtwarza się wyciszony). Tytuł i lead mogą zostać puste, "
            "jeśli ma być samo zdjęcie albo film."
        )
        self.fields["title"].required = False
        self.fields["title"].widget = RichTextWidget(compact=True)
        self.fields["title"].help_text = (
            "Opcjonalny. Pogrubienie i kursywa. Zostaw pusty razem z leadem, "
            "jeśli slajd ma być samym zdjęciem."
        )
        self.fields["lead"].required = False
        self.fields["lead"].help_text = (
            "Opcjonalny. Razem z tytułem może zostać pusty."
        )

    def clean(self):
        cleaned = super().clean()
        media_type = cleaned.get("media_type")
        if media_type == HeroSlide.MEDIA_IMAGE and not (cleaned.get("image") or self.instance.image):
            self.add_error("image", "Dodaj zdjęcie desktop.")
        if media_type == HeroSlide.MEDIA_VIDEO and not (
            cleaned.get("video") or cleaned.get("video_url") or self.instance.video
        ):
            self.add_error("video", "Dodaj plik filmu lub link do filmu.")
        return cleaned


class PromotionSlideForm(StyledModelForm):
    line_1 = forms.CharField(label="Linia 1", required=False)
    line_2 = forms.CharField(label="Linia 2", required=False)
    line_3 = forms.CharField(label="Linia 3", required=False)

    class Meta:
        model = PromotionSlide
        fields = (
            "text", "link_label", "link_url", "active_from", "active_until",
            "sort_order", "is_active",
        )
        widgets = {
            "active_from": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date", "class": "cms-input"},
            ),
            "active_until": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date", "class": "cms-input"},
            ),
        }

    def __init__(self, *args, **kwargs):
        from django.utils import timezone

        from cms.services import promotion_richtext_lines

        super().__init__(*args, **kwargs)
        self.fields["text"].required = False
        self.fields["text"].widget = forms.HiddenInput()
        for name in ("line_1", "line_2", "line_3"):
            self.fields[name].widget = RichTextWidget(compact=True, show_help=False)
            self.fields[name].required = False
        self.fields["link_label"].help_text = (
            "Przycisk zostaje na stałe obok przesuwających się linijek."
        )
        self.fields["active_from"].input_formats = [
            "%Y-%m-%d",
            "%Y-%m-%dT%H:%M",
            "%Y-%m-%d %H:%M",
            "%d.%m.%Y",
        ]
        self.fields["active_until"].input_formats = list(self.fields["active_from"].input_formats)
        self.fields["active_from"].help_text = "Po zapisie data zostaje w formularzu."
        self.fields["active_until"].help_text = "Po zapisie data zostaje w formularzu."

        lines = promotion_richtext_lines(self.instance.text) if self.instance.pk else []
        self.fields["line_1"].initial = lines[0] if len(lines) > 0 else ""
        self.fields["line_2"].initial = lines[1] if len(lines) > 1 else ""
        self.fields["line_3"].initial = lines[2] if len(lines) > 2 else ""

        for name in ("active_from", "active_until"):
            value = getattr(self.instance, name, None) if self.instance.pk else None
            if not value:
                continue
            if timezone.is_aware(value):
                value = timezone.localtime(value)
            formatted = value.strftime("%Y-%m-%d")
            self.initial[name] = formatted
            self.fields[name].initial = formatted

    def clean(self):
        from django.utils import timezone

        cleaned = super().clean()
        from django.utils.html import strip_tags

        from cms.services import _inline_richtext

        lines = []
        for key in ("line_1", "line_2", "line_3"):
            raw = (cleaned.get(key) or "").strip()
            if strip_tags(raw).strip():
                lines.append(_inline_richtext(raw))
        cleaned["text"] = "\n".join(lines)

        for name, hour, minute, second in (
            ("active_from", 0, 0, 0),
            ("active_until", 23, 59, 59),
        ):
            value = cleaned.get(name)
            if not value:
                continue
            if timezone.is_aware(value):
                value = timezone.localtime(value)
            value = value.replace(hour=hour, minute=minute, second=second, microsecond=0)
            if timezone.is_naive(value):
                value = timezone.make_aware(value, timezone.get_current_timezone())
            cleaned[name] = value

        if cleaned.get("active_from") and cleaned.get("active_until"):
            if cleaned["active_from"] >= cleaned["active_until"]:
                self.add_error("active_until", "Data końcowa musi być późniejsza od początkowej.")
        return cleaned


class FormWidgetForm(StyledModelForm):
    class Meta:
        model = FormWidget
        fields = (
            "title", "slug", "description", "image", "recipient_email",
            "required_fields_text", "consent_text", "thanks_image", "thanks_text",
            "is_active",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["slug"].help_text = (
            "Dla zamówienia katalogu wpisz zamow-katalog. "
            "Strona formularza: /formularz/ta-nazwa/ albo /zamow-katalog/."
        )
        self.fields["image"].help_text = "Grafika obok formularza, z opisem w polu powyżej."
        self.fields["thanks_image"].help_text = "Grafika po poprawnym wysłaniu."
        self.fields["recipient_email"].help_text = "Na ten adres przychodzą zgłoszenia."
        self.fields["image"].widget.attrs.setdefault("accept", "image/*")
        self.fields["thanks_image"].widget.attrs.setdefault("accept", "image/*")


class SalesPointForm(StyledModelForm):
    class Meta:
        model = SalesPoint
        fields = (
            "name",
            "sort_name",
            "voivodeship",
            "city",
            "address",
            "phone",
            "email",
            "website_url",
            "latitude",
            "longitude",
            "offer_type",
            "is_active",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["website_url"].help_text = (
            "Możesz wpisać www.firma.pl albo pełny adres. "
            "Nie trzeba dodawać https://."
        )
        self.fields["website_url"].widget.attrs.setdefault(
            "placeholder", "www.przyklad.pl"
        )
        self.fields["sort_name"].help_text = (
            "Lista punktów sortuje się alfabetycznie według tego pola. Zostaw puste, "
            "a uzupełni się samo (bez PPHU, PHU itd.)."
        )
        self.fields["email"].widget = forms.Textarea(attrs={"rows": 2, "class": "cms-input"})
        self.fields["latitude"].widget.attrs.setdefault("placeholder", "51.436519")
        self.fields["longitude"].widget.attrs.setdefault("placeholder", "19.225727")


class FloatingPromotionForm(StyledModelForm):
    class Meta:
        model = FloatingPromotion
        fields = ("placement", "image", "link_url", "is_active")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["placement"].help_text = (
            "Widget boczny wysuwa się przy otwarciu strony i chowa sam. "
            "Okno dialogowe zamyka się krzyżykiem X. "
            "Oba pokazują się danemu odwiedzającemu raz na trzy dni."
        )


class ReviewForm(StyledModelForm):
    class Meta:
        model = Review
        fields = ("quote", "author", "sort_order", "is_active")


class ProductGroupForm(StyledModelForm):
    class Meta:
        model = ProductGroup
        fields = (
            "title",
            "slug",
            "image",
            "open_single_product",
            "sort_order",
            "is_active",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["image"].label = "Zdjęcie kategorii"
        self.fields["image"].help_text = (
            "Kafelek na stronie /produkty/ oraz w sekcji produktów na stronie głównej."
        )
        self.fields["image"].widget.attrs.setdefault("accept", "image/*")
        self.fields["open_single_product"].help_text = (
            "Jak Piasek fugowy / Beton towarowy: zaznacz Tak, dodaj zdjęcie kategorii "
            "i dokładnie jeden aktywny produkt. Kliknięcie zdjęcia na /produkty/ otworzy "
            "od razu kartę produktu. Przy dwóch i więcej produktach zawsze widać listę."
        )


class ProductsCtaForm(StyledModelForm):
    class Meta:
        model = ContentBlock
        fields = ("title", "body", "button_label", "button_url")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["title"].label = "Nagłówek"
        self.fields["body"].label = "Treść"
        self.fields["button_label"].label = "Tekst przycisku / linku"
        self.fields["button_url"].label = "Adres linku"
        self.fields["button_url"].help_text = "Np. /#kontakt albo /gdzie-kupic/"
        self.fields["button_url"].widget.attrs.setdefault("placeholder", "/#kontakt")


class ProductForm(StyledModelForm):
    class Meta:
        model = Product
        fields = (
            "card_type",
            "group",
            "title",
            "slug",
            "subtitle",
            "description",
            "description_extra",
            "image",
            "show_main_image",
            "show_packshot",
            "packshot_columns",
            "related_products",
            "related_tips",
            "show_related_products",
            "sort_order",
            "is_active",
        )
        widgets = {
            "card_type": forms.RadioSelect,
            "packshot_columns": forms.RadioSelect,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["group"].queryset = ProductGroup.objects.filter(
            Q(is_active=True) | Q(pk=self.instance.group_id or 0)
        ).order_by("sort_order", "title")
        self.fields["group"].help_text = (
            "Produkt należy do jednej kategorii. Niepotrzebną kategorię (np. testową) "
            "usuniesz w Produkty → zakładka Kategorie (przycisk Usuń)."
        )
        self.fields["image"].widget.attrs.setdefault("accept", "image/*")
        self.fields["related_products"].queryset = Product.objects.exclude(
            pk=self.instance.pk
        ).select_related("group").order_by("title")
        self.fields["related_products"].widget = forms.MultipleHiddenInput()
        self.fields["related_tips"].queryset = Tip.objects.filter(is_published=True).order_by(
            "-published_at", "title"
        )
        self.fields["related_tips"].widget = forms.MultipleHiddenInput()
        self.fields["related_tips"].required = False
        self.fields["show_related_products"].help_text = (
            "Odznacz, jeśli sekcja „Sprawdź inne produkty” ma zniknąć ze strony."
        )
        self.fields["slug"].help_text = (
            "Zmiana adresu zachowuje stary link i przekierowuje na nowy."
        )
        self.fields["subtitle"].help_text = (
            "Tekst pod nazwą produktu na pasku kategorii karty. Może zostać puste."
        )
        self.fields["card_type"].widget = forms.HiddenInput()
        self.fields["packshot_columns"].widget = forms.HiddenInput()



class ProductAttributeAssignmentForm(StyledModelForm):
    attribute = forms.ModelChoiceField(
        queryset=ProductAttribute.objects.order_by("sort_order", "name"),
        required=False,
        label="Atrybut",
        empty_label="— wybierz atrybut —",
    )
    new_attribute_name = forms.CharField(
        required=False,
        label="Nowy atrybut",
        widget=forms.TextInput(attrs={"placeholder": "np. Format"}),
    )
    show_in_filters = forms.BooleanField(
        required=False,
        label="W filtrach na stronie",
    )
    new_option_value = forms.CharField(
        required=False,
        label="Nowa wartość",
        widget=forms.TextInput(attrs={"placeholder": "np. 60 × 60 cm"}),
    )
    new_option_icon_display = forms.CharField(
        required=False,
        widget=forms.HiddenInput(),
    )

    class Meta:
        model = ProductAttributeAssignment
        fields = ("option", "sort_order")
        labels = {"option": "Wartość"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["option"].required = False
        self.fields["option"].queryset = ProductAttributeOption.objects.select_related(
            "attribute"
        ).order_by("attribute__sort_order", "attribute__name", "sort_order", "value")
        self.fields["option"].empty_label = "— wybierz wartość —"

        if self.instance.pk and self.instance.option_id:
            attribute = self.instance.option.attribute
            self.fields["attribute"].initial = attribute.pk
            self.fields["show_in_filters"].initial = attribute.show_in_filters
            self.fields["option"].queryset = ProductAttributeOption.objects.filter(
                attribute=attribute
            ).order_by("sort_order", "value")

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("DELETE"):
            return cleaned

        attribute = cleaned.get("attribute")
        new_attribute_name = (cleaned.get("new_attribute_name") or "").strip()
        option = cleaned.get("option")
        new_option_value = (cleaned.get("new_option_value") or "").strip()

        if (
            not self.instance.pk
            and not attribute
            and not new_attribute_name
            and not option
            and not new_option_value
        ):
            return cleaned

        if not attribute and not new_attribute_name:
            raise forms.ValidationError("Wybierz atrybut lub podaj nazwę nowego atrybutu.")
        if attribute and new_attribute_name:
            raise forms.ValidationError("Wybierz istniejący atrybut albo podaj nazwę nowego — nie oba naraz.")
        icon_display = (self.cleaned_data.get("new_option_icon_display") or "").strip()
        if not option and not new_option_value and not icon_display:
            raise forms.ValidationError("Wybierz wartość lub podaj nową wartość atrybutu.")
        if option and new_option_value:
            raise forms.ValidationError("Wybierz istniejącą wartość albo podaj nową — nie oba naraz.")

        if option and attribute and option.attribute_id != attribute.pk:
            raise forms.ValidationError("Wybrana wartość nie należy do wskazanego atrybutu.")

        if new_option_value:
            from cms.services import _inline_richtext

            cleaned["new_option_value"] = _inline_richtext(new_option_value) or new_option_value
            cleaned["option"] = None

        if new_attribute_name:
            cleaned["attribute"] = None

        return cleaned

    def save(self, commit=True):
        if self.cleaned_data.get("DELETE"):
            if self.instance.pk:
                self.instance.delete()
            return self.instance

        attribute = self.cleaned_data.get("attribute")
        new_attribute_name = (self.cleaned_data.get("new_attribute_name") or "").strip()
        show_in_filters = self.cleaned_data.get("show_in_filters") or False
        option = self.cleaned_data.get("option")
        new_option_value = (self.cleaned_data.get("new_option_value") or "").strip()

        if new_attribute_name:
            from django.utils.text import slugify

            slug = slugify(new_attribute_name)
            attribute, _ = ProductAttribute.objects.get_or_create(
                slug=slug,
                defaults={
                    "name": new_attribute_name,
                    "show_in_filters": show_in_filters,
                },
            )
            if attribute.name != new_attribute_name:
                attribute.name = new_attribute_name
            attribute.show_in_filters = show_in_filters
            attribute.save()
        elif attribute:
            attribute.show_in_filters = show_in_filters
            attribute.save(update_fields=["show_in_filters"])

        icon_display = (self.cleaned_data.get("new_option_icon_display") or "").strip()
        if new_option_value or icon_display:
            stored_value = new_option_value
            if not stored_value and icon_display:
                stored_value = "\u2014"
            option, created = ProductAttributeOption.objects.get_or_create(
                attribute=attribute,
                value=stored_value,
                defaults={"sort_order": 0, "icon_display": icon_display},
            )
            if not created and icon_display and option.icon_display != icon_display:
                option.icon_display = icon_display
                option.save(update_fields=["icon_display"])
        elif option and option.attribute_id != attribute.pk:
            option = ProductAttributeOption.objects.get(pk=option.pk)

        assignment = super().save(commit=False)
        assignment.option = option
        if commit:
            assignment.save()
        return assignment


class BaseProductAttributeAssignmentFormSet(forms.BaseInlineFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return
        has_assignment = False
        for form in self.forms:
            if not form.cleaned_data or form.cleaned_data.get("DELETE"):
                continue
            attribute = form.cleaned_data.get("attribute")
            new_attribute_name = (form.cleaned_data.get("new_attribute_name") or "").strip()
            option = form.cleaned_data.get("option")
            new_option_value = (form.cleaned_data.get("new_option_value") or "").strip()
            if attribute or new_attribute_name or option or new_option_value or form.instance.pk:
                has_assignment = True
        if not has_assignment and not self.instance:
            return

    def save(self, commit=True):
        assignments = []
        for form in self.forms:
            if not form.cleaned_data or form.cleaned_data.get("DELETE"):
                if form.instance.pk:
                    form.instance.delete()
                continue
            attribute = form.cleaned_data.get("attribute")
            new_attribute_name = (form.cleaned_data.get("new_attribute_name") or "").strip()
            option = form.cleaned_data.get("option")
            new_option_value = (form.cleaned_data.get("new_option_value") or "").strip()
            if (
                not form.instance.pk
                and not attribute
                and not new_attribute_name
                and not option
                and not new_option_value
            ):
                continue
            if (
                form.instance.pk
                and not form.has_changed()
                and not new_option_value
                and not new_attribute_name
            ):
                assignments.append(form.instance)
                continue
            assignments.append(form.save(commit=commit))
        return assignments


ProductAttributeAssignmentFormSet = inlineformset_factory(
    Product,
    ProductAttributeAssignment,
    form=ProductAttributeAssignmentForm,
    formset=BaseProductAttributeAssignmentFormSet,
    fields=("option", "sort_order"),
    extra=0,
    can_delete=True,
)

class ProductPinInlineForm(StyledModelForm):
    # Client-side index of a not-yet-saved gallery tile ("pending:N" → N).
    gallery_pending = forms.CharField(required=False, widget=forms.HiddenInput())

    class Meta:
        model = ProductPin
        fields = ("gallery_image", "x", "y", "text", "sort_order")
        widgets = {
            "gallery_image": forms.HiddenInput(),
            "x": forms.HiddenInput(),
            "y": forms.HiddenInput(),
            "sort_order": forms.HiddenInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["text"].required = False
        self.fields["gallery_image"].required = False
        self.fields["text"].widget = forms.Textarea(attrs={"class": "cms-textarea", "rows": 3})
        # Queryset is finalized in BaseProductPinFormSet._construct_form after the
        # parent product FK is assigned (instance.product_id is still None here).
        self.fields["gallery_image"].queryset = ProductGalleryImage.objects.none()

    def clean(self):
        cleaned = super().clean()
        text = (cleaned.get("text") or "").strip()
        gallery_image = cleaned.get("gallery_image")
        pending = (cleaned.get("gallery_pending") or "").strip()
        product_id = getattr(self.instance, "product_id", None)
        if cleaned.get("DELETE"):
            return cleaned
        if not text and not gallery_image and not pending:
            cleaned["DELETE"] = True
            self.cleaned_data["DELETE"] = True
            return cleaned
        if not text:
            self.add_error("text", "Wpisz treść pinu.")
        if gallery_image and product_id and gallery_image.product_id != product_id:
            self.add_error("gallery_image", "Wybrane zdjęcie nie należy do tego produktu.")
        cleaned["text"] = text
        return cleaned


class BaseProductPinFormSet(forms.BaseInlineFormSet):
    def _construct_form(self, i, **kwargs):
        form = super()._construct_form(i, **kwargs)
        product_id = getattr(self.instance, "pk", None) or getattr(form.instance, "product_id", None)
        queryset = ProductGalleryImage.objects.filter(product_id=product_id)
        posted = ""
        if self.data:
            posted = str(self.data.get(f"{form.prefix}-gallery_image") or "").strip()
        if posted.isdigit():
            queryset = ProductGalleryImage.objects.filter(pk=posted) | queryset
        form.fields["gallery_image"].queryset = queryset.distinct()
        form.empty_permitted = True
        return form

    def apply_pending_gallery_images(self, gallery_formset):
        """Map pins targeting pending:N tiles onto gallery images saved in this POST."""
        index_map = {}
        for index, gform in enumerate(gallery_formset.forms):
            cleaned = getattr(gform, "cleaned_data", None) or {}
            if cleaned.get("DELETE"):
                continue
            if gform.instance.pk:
                index_map[str(index)] = gform.instance

        enabled_ids = set()
        for form in self.forms:
            cleaned = getattr(form, "cleaned_data", None) or {}
            if not cleaned or cleaned.get("DELETE"):
                continue
            pending = str(cleaned.get("gallery_pending") or "").strip()
            if not pending:
                continue
            gallery = index_map.get(pending)
            if not gallery:
                continue
            cleaned["gallery_image"] = gallery
            form.instance.gallery_image = gallery
            enabled_ids.add(gallery.pk)
        if enabled_ids:
            ProductGalleryImage.objects.filter(pk__in=enabled_ids).update(pins_enabled=True)

    def save(self, commit=True):
        saved = []
        enabled_gallery_ids = set()
        for form in self.forms:
            if not form.cleaned_data:
                continue
            if form.cleaned_data.get("DELETE"):
                if form.instance.pk:
                    form.instance.delete()
                continue
            text = (form.cleaned_data.get("text") or "").strip()
            if not text:
                continue
            gallery_image = form.cleaned_data.get("gallery_image")
            if gallery_image and not ProductGalleryImage.objects.filter(pk=gallery_image.pk).exists():
                continue
            if gallery_image:
                enabled_gallery_ids.add(gallery_image.pk)
            saved.append(form.save(commit=commit))
        if enabled_gallery_ids:
            ProductGalleryImage.objects.filter(pk__in=enabled_gallery_ids).update(pins_enabled=True)
        return saved


ProductPinFormSet = inlineformset_factory(
    Product,
    ProductPin,
    form=ProductPinInlineForm,
    formset=BaseProductPinFormSet,
    fields=("gallery_image", "x", "y", "text", "sort_order"),
    extra=0,
    can_delete=True,
)


class ProductGalleryInlineForm(StyledModelForm):
    class Meta:
        model = ProductGalleryImage
        fields = ("image", "alt", "pins_enabled", "sort_order")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["image"].widget.attrs.setdefault("accept", "image/*")
        self.fields["sort_order"].widget = forms.HiddenInput()
        self.fields["alt"].widget.attrs.setdefault("placeholder", "Tekst alternatywny (opcjonalnie)")

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("DELETE"):
            return cleaned
        image = cleaned.get("image")
        clearing = image is False
        has_existing = bool(self.instance.pk and self.instance.image)
        if clearing or (not image and not has_existing):
            cleaned["DELETE"] = True
            return cleaned
        # Keep storefront pins active when checkbox is on or DB already has pins.
        if cleaned.get("pins_enabled"):
            return cleaned
        if self.instance.pk and self.instance.pins.exists():
            cleaned["pins_enabled"] = True
        return cleaned


ProductGalleryFormSet = inlineformset_factory(
    Product,
    ProductGalleryImage,
    form=ProductGalleryInlineForm,
    fields=("image", "alt", "pins_enabled", "sort_order"),
    extra=0,
    can_delete=True,
)


class ProductPackshotInlineForm(StyledModelForm):
    class Meta:
        model = ProductPackshotImage
        fields = ("image", "caption", "sort_order")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["image"].widget.attrs.setdefault("accept", "image/*")
        self.fields["sort_order"].widget = forms.HiddenInput()
        self.fields["caption"].widget = RichTextWidget(compact=True, show_help=False)
        self.fields["caption"].required = False

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("DELETE"):
            return cleaned
        image = cleaned.get("image")
        clearing = image is False
        has_existing = bool(self.instance.pk and self.instance.image)
        if clearing or (not image and not has_existing):
            # Drop blank rows — empty formset slots must never become ghost images.
            cleaned["DELETE"] = True
        return cleaned


ProductPackshotFormSet = inlineformset_factory(
    Product,
    ProductPackshotImage,
    form=ProductPackshotInlineForm,
    fields=("image", "caption", "sort_order"),
    extra=0,
    can_delete=True,
)


class ProductColorInlineForm(StyledModelForm):
    class Meta:
        model = ProductColorImage
        fields = ("image", "caption", "sort_order")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["image"].widget.attrs.setdefault("accept", "image/*")
        self.fields["sort_order"].widget = forms.HiddenInput()
        self.fields["caption"].widget = RichTextWidget(compact=True, show_help=False)
        self.fields["caption"].required = False

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("DELETE"):
            return cleaned
        image = cleaned.get("image")
        clearing = image is False
        has_existing = bool(self.instance.pk and self.instance.image)
        if clearing or (not image and not has_existing):
            cleaned["DELETE"] = True
        return cleaned


ProductColorFormSet = inlineformset_factory(
    Product,
    ProductColorImage,
    form=ProductColorInlineForm,
    fields=("image", "caption", "sort_order"),
    extra=0,
    can_delete=True,
)


class SurfaceItemForm(StyledModelForm):
    class Meta:
        model = SurfaceItem
        fields = (
            "title",
            "slug",
            "surface_type",
            "image",
            "filter_product_name",
            "filter_category",
            "filter_application",
            "filter_surface",
            "filter_format",
            "filter_thickness",
            "filter_color",
            "filter_load",
            "sort_order",
            "is_active",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["surface_type"].label = "Grupa produktowa / rodzaj powierzchni"
        self.fields["surface_type"].queryset = SurfaceType.objects.order_by("sort_order", "name")
        self.fields["title"].help_text = (
            "Nazwa koloru, np. onyx. Pozycje na stronie koloru dodajesz ręcznie poniżej — nic nie zaciąga się z produktów."
        )
        self.fields["image"].help_text = "Zdjęcie faktury koloru — miniatura na liście barw."
        self.fields["image"].widget.attrs.setdefault("accept", "image/*")


class SurfaceColorEntryForm(StyledModelForm):
    class Meta:
        model = SurfaceColorEntry
        fields = ("image", "name", "url", "surface_type", "sort_order")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["image"].widget.attrs.setdefault("accept", "image/*")
        self.fields["sort_order"].widget = forms.HiddenInput()
        self.fields["name"].required = False
        self.fields["url"].required = False
        self.fields["url"].label = "Link do produktu"
        self.fields["surface_type"].required = False
        self.fields["surface_type"].queryset = SurfaceType.objects.order_by("sort_order", "name")
        self.fields["surface_type"].label = "Grupa produktowa / rodzaj powierzchni"
        self.fields["surface_type"].empty_label = "— wybierz —"

    def clean_url(self):
        url = (self.cleaned_data.get("url") or "").strip()
        if not url:
            return ""
        if url.startswith(("http://", "https://", "/")):
            return url
        raise forms.ValidationError("Podaj adres zaczynający się od / albo https://")

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("DELETE"):
            return cleaned
        name = (cleaned.get("name") or "").strip()
        cleaned["name"] = name
        image = cleaned.get("image")
        url = (cleaned.get("url") or "").strip()
        surface_type = cleaned.get("surface_type")
        has_existing_image = bool(self.instance.pk and self.instance.image)
        has_image = bool(image) and image is not False
        if not name and not has_image and not has_existing_image and not url and not surface_type:
            cleaned["DELETE"] = True
            return cleaned
        if not name:
            self.add_error("name", "Podaj nazwę pozycji.")
        return cleaned


class BaseSurfaceColorEntryFormSet(forms.BaseInlineFormSet):
    def _should_delete_form(self, form):
        if super()._should_delete_form(form):
            return True
        if not getattr(form, "cleaned_data", None):
            return False
        name = (form.cleaned_data.get("name") or "").strip()
        return not name

    def save(self, commit=True):
        seen = set()
        for form in self.forms:
            data = getattr(form, "cleaned_data", None)
            if not data or self._should_delete_form(form):
                continue
            key = (
                (data.get("name") or "").strip().lower(),
                getattr(data.get("surface_type"), "pk", data.get("surface_type")),
            )
            if key in seen and not form.instance.pk:
                form.cleaned_data["DELETE"] = True
                continue
            seen.add(key)
        return super().save(commit=commit)


SurfaceColorEntryFormSet = inlineformset_factory(
    SurfaceItem,
    SurfaceColorEntry,
    form=SurfaceColorEntryForm,
    formset=BaseSurfaceColorEntryFormSet,
    fields=("image", "name", "url", "surface_type", "sort_order"),
    extra=0,
    can_delete=True,
)


class SurfaceCategoryForm(StyledModelForm):
    class Meta:
        model = SurfaceCategory
        fields = ("name", "slug", "parent", "description", "sort_order", "is_active")


class SurfaceTypeForm(StyledModelForm):
    class Meta:
        model = SurfaceType
        fields = ("name", "slug", "image", "icon", "sort_order", "is_active")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["image"].label = "Zdjęcie grupy"
        self.fields["image"].help_text = "Opcjonalne zdjęcie grupy w panelu."
        self.fields["image"].widget.attrs.setdefault("accept", "image/*")
        self.fields["icon"].help_text = (
            "Mała ikona rodzaju powierzchni przy ręcznych pozycjach na stronie koloru. "
            "Możesz wgrać TOP ARTE, AVANGARDE, COLORATTO, DIAMENTI, MAŁA ARCHITEKTURA."
        )
        self.fields["icon"].widget.attrs.setdefault("accept", "image/*")


class TipForm(StyledModelForm):
    class Meta:
        model = Tip
        fields = (
            "title",
            "slug",
            "excerpt",
            "body",
            "image",
            "published_at",
            "is_published",
        )
        widgets = {
            "published_at": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date", "class": "cms-input"},
            )
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["published_at"].input_formats = ["%Y-%m-%d", "%d.%m.%Y", "%d-%m-%Y"]
        self.fields["slug"].label = "Adres w linku"
        self.fields["slug"].help_text = (
            "Fragment adresu strony, np. moja-porada. "
            "Po zmianie stary link automatycznie przekieruje na nowy."
        )
        self.fields["image"].label = "Zdjęcie główne"
        self.fields["image"].help_text = (
            "Miniatura na liście i na stronie głównej. "
            "Kolejne zdjęcia dodasz poniżej w sekcji „Zdjęcia / galeria”."
        )
        self.fields["image"].widget.attrs.setdefault("accept", "image/*")


class TipGalleryImageForm(StyledModelForm):
    class Meta:
        model = TipGalleryImage
        fields = ("image", "alt", "layout", "sort_order")


TipGalleryFormSet = inlineformset_factory(
    Tip, TipGalleryImage, form=TipGalleryImageForm,
    fields=("image", "alt", "layout", "sort_order"), extra=1, can_delete=True,
)


class NewsPostForm(StyledModelForm):
    class Meta:
        model = NewsPost
        fields = (
            "title",
            "slug",
            "excerpt",
            "body",
            "image",
            "published_at",
            "is_published",
        )
        widgets = {
            "published_at": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date", "class": "cms-input"},
            )
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["published_at"].input_formats = ["%Y-%m-%d", "%d.%m.%Y", "%d-%m-%Y"]
        self.fields["slug"].label = "Adres w linku"
        self.fields["slug"].help_text = (
            "Fragment adresu strony, np. nowa-aktualnosc. "
            "Po zmianie stary link automatycznie przekieruje na nowy."
        )
        self.fields["image"].label = "Zdjęcie główne"
        self.fields["image"].help_text = (
            "Miniatura na liście i na stronie głównej. "
            "Kolejne zdjęcia dodasz poniżej w sekcji „Zdjęcia / galeria”."
        )
        self.fields["image"].widget.attrs.setdefault("accept", "image/*")


class NewsGalleryImageForm(StyledModelForm):
    class Meta:
        model = NewsGalleryImage
        fields = ("image", "alt", "layout", "sort_order")


NewsGalleryFormSet = inlineformset_factory(
    NewsPost, NewsGalleryImage, form=NewsGalleryImageForm,
    fields=("image", "alt", "layout", "sort_order"), extra=1, can_delete=True,
)


class DownloadCategoryForm(StyledModelForm):
    class Meta:
        model = DownloadCategory
        fields = ("label", "slug", "sort_order")


class DownloadItemForm(StyledModelForm):
    class Meta:
        model = DownloadItem
        fields = ("category", "title", "file_number", "file", "kind", "sort_order", "is_published")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["file"].widget.attrs["accept"] = ".pdf,.zip,application/pdf,application/zip"
        self.fields["file"].widget.attrs["data_hint"] = "PDF lub ZIP"


class JobOpeningForm(StyledModelForm):
    class Meta:
        model = JobOpening
        fields = (
            "title",
            "slug",
            "location",
            "employment_type",
            "excerpt",
            "body",
            "image",
            "application_email",
            "sort_order",
            "is_active",
        )


class LegalDocumentForm(StyledModelForm):
    class Meta:
        model = LegalDocument
        fields = ("title", "slug", "body", "is_active")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["slug"].required = False
        self.fields["slug"].help_text = (
            "Zostaw puste — uzupełni się z tytułu. Musi być unikalny."
        )

    def clean_slug(self):
        slug = (self.cleaned_data.get("slug") or "").strip()
        title = self.cleaned_data.get("title") or ""
        if not slug:
            slug = slugify(title)
        if not slug:
            raise forms.ValidationError("Podaj tytuł albo slug.")
        qs = LegalDocument.objects.filter(slug=slug)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Ten slug jest już zajęty.")
        return slug

    def clean_body(self):
        from cms.richtext import normalize_richtext_html

        return normalize_richtext_html(self.cleaned_data.get("body"))

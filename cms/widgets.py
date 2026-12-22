from django import forms


class CMSFileInput(forms.FileInput):
    template_name = "cms/widgets/file_input.html"

    def use_required_attribute(self, initial):
        # Hidden file inputs fail HTML5 validation silently (no native tooltip).
        return False


class CMSClearableFileInput(forms.ClearableFileInput):
    template_name = "cms/widgets/clearable_file_input.html"

    def use_required_attribute(self, initial):
        return False


class RichTextWidget(forms.Textarea):
    template_name = "cms/widgets/rich_textarea.html"

    def __init__(self, attrs=None, compact=False, show_help=True):
        attrs = {"class": "cms-textarea cms-richtext-source", **(attrs or {})}
        super().__init__(attrs)
        self.compact = compact
        self.show_help = show_help

    def use_required_attribute(self, initial):
        return False

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        context["widget"]["compact"] = self.compact
        context["widget"]["show_help"] = self.show_help
        return context

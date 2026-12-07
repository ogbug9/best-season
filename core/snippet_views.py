from wagtail.snippets.views.snippets import SnippetViewSet


class InterfaceTextViewSet(SnippetViewSet):
    search_backend_name = None
    search_fields = ["label", "text"]

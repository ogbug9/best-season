from uuid import uuid4


def initialize_page_stream(pages, field_name, block_type, value, revision_model, content_type_model):
    """Backfill a new field without publishing or changing existing revision content."""
    using = pages.db
    model = pages.model
    field = model._meta.get_field(field_name)
    content_type = content_type_model.objects.using(using).filter(
        app_label=model._meta.app_label, model=model._meta.model_name,
    ).first()
    for page in pages.iterator():
        if getattr(page, field_name):
            continue
        stream = field.to_python([{"type": block_type, "value": value, "id": str(uuid4())}])
        setattr(page, field_name, stream)
        pages.filter(pk=page.pk).update(**{field_name: stream})
        if content_type is None:
            continue
        revisions = revision_model.objects.using(using).filter(
            content_type_id=content_type.pk, object_id=str(page.pk),
        )
        serialized = field.value_to_string(page)
        for revision in revisions.iterator():
            if field_name not in revision.content:
                revision.content[field_name] = serialized
                revisions.filter(pk=revision.pk).update(content=revision.content)

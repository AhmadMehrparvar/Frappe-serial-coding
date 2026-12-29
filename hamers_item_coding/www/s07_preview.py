"""Guard the disposable preview before serving any report UI."""

from hamers_item_coding.eiva_cfo_reporting.s07_preview import require_preview_access


def get_context(context):
	require_preview_access()
	context.no_cache = 1
	context.title = "Unapproved Balance Sheet Preview"

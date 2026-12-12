"""Context processor providing the current user's product comparison list."""

COMPARE_SESSION_KEY = 'compare_product_ids'


def compare_context(request):
    compare_ids = request.session.get(COMPARE_SESSION_KEY, [])
    return {
        'compare_product_ids': compare_ids,
        'compare_count': len(compare_ids),
    }

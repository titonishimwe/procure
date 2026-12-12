"""Context processor exposing the bidder's draft Quote Basket."""

QUOTE_BASKET_SESSION_KEY = 'quote_basket'
QUOTE_DRAFT_SESSION_KEY = 'quote_draft'


def quote_basket_context(request):
    basket = request.session.get(QUOTE_BASKET_SESSION_KEY, {})
    if isinstance(basket, list):
        basket_ids = [int(x) for x in basket if str(x).isdigit()]
    elif isinstance(basket, dict):
        basket_ids = [int(k) for k in basket.keys() if str(k).isdigit()]
    else:
        basket_ids = []
    return {
        'quote_basket_ids': basket_ids,
        'quote_basket_count': len(basket_ids),
    }

# Change the import at the top of the file
from django.conf import settings
import razorpay

razorpay_client = razorpay.Client(
    auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))

def create_order(amount, currency='INR'):
    """Create a Razorpay Order"""
    # Convert Decimal to float for JSON serialization
    amount_float = float(amount)
    data = {
        'amount': int(amount_float * 100),  # Razorpay expects amount in paise
        'currency': currency,
        'payment_capture': '1'  # Auto capture payment
    }
    order = razorpay_client.order.create(data=data)
    return order

def verify_payment_signature(razorpay_order_id, razorpay_payment_id, razorpay_signature):
    """Verify the payment signature"""
    try:
        razorpay_client.utility.verify_payment_signature({
            'razorpay_order_id': razorpay_order_id,
            'razorpay_payment_id': razorpay_payment_id,
            'razorpay_signature': razorpay_signature
        })
        return True
    except Exception:
        return False
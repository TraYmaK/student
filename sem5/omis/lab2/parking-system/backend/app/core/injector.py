"""Small per-request dependency injector corresponding to the UML AppInjector."""

from sqlalchemy.orm import Session


class AppInjector:
    def __init__(self, db: Session):
        self.db = db

    def configure(self):
        return self

    def get_booking_controller(self):
        from app.services.booking_service import BookingController

        return BookingController(self.db)

    def get_spot_service(self):
        from app.services.parking_service import SpotService

        return SpotService(self.db)

    def get_payment_service(self):
        from app.services.payment_service import PaymentService

        return PaymentService(self.db)

    # Method spellings used by the source class diagram.
    getBookingController = get_booking_controller
    getSpotService = get_spot_service
    getPaymentService = get_payment_service

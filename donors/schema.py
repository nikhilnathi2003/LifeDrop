"""Venkata Charan Sai Doniparthi: GraphQL API with graphene-django (Week 7).

Open /graphql/ in a browser for GraphiQL. Example query:

    {
      allRequests(bloodType: "O-", limit: 5) { id patient city urgency bloodType { name } }
      allDrives { title date bookedCount bloodTypesNeeded { name } }
    }

Example mutation (anyone):

    mutation {
      createContactMessage(name: "Ana", email: "ana@example.com",
                           subject: "Hello", message: "Great app") { ok errors }
    }

updateRequestStatus(id, status) needs a logged-in user who owns the request.
"""
import graphene
from graphene_django import DjangoObjectType

from .forms import ContactForm
from .models import BloodRequest, BloodType, DonationDrive


class BloodTypeType(DjangoObjectType):
    class Meta:
        model = BloodType
        fields = ("id", "name", "slug")

    can_receive_from = graphene.List(graphene.String)

    def resolve_can_receive_from(self, info):
        return self.donor_type_names()


class BloodRequestType(DjangoObjectType):
    class Meta:
        model = BloodRequest
        # no requester / phone / email: only public request details
        fields = ("id", "patient", "blood_type", "hospital", "city", "units",
                  "urgency", "status", "notes", "created_at")
        convert_choices_to_enum = False


class DonationDriveType(DjangoObjectType):
    class Meta:
        model = DonationDrive
        fields = ("id", "title", "date", "start_time", "end_time", "place", "city",
                  "slots", "urgency", "description", "blood_types_needed")
        convert_choices_to_enum = False

    booked_count = graphene.Int()

    def resolve_booked_count(self, info):
        return self.bookings.count()


class Query(graphene.ObjectType):
    all_requests = graphene.List(
        BloodRequestType, blood_type=graphene.String(), city=graphene.String(),
        status=graphene.String(), limit=graphene.Int(default_value=50))
    request_by_id = graphene.Field(BloodRequestType, id=graphene.ID(required=True))
    all_drives = graphene.List(DonationDriveType)
    blood_types = graphene.List(BloodTypeType)

    def resolve_all_requests(self, info, blood_type=None, city=None, status=None, limit=50):
        qs = BloodRequest.objects.select_related("blood_type")
        if blood_type:
            qs = qs.filter(blood_type__name__iexact=blood_type)
        if city:
            qs = qs.filter(city__icontains=city)
        qs = qs.filter(status=status) if status else qs.active()
        return qs[:max(1, min(limit, 100))]

    def resolve_request_by_id(self, info, id):
        return BloodRequest.objects.select_related("blood_type").filter(pk=id).first()

    def resolve_all_drives(self, info):
        return DonationDrive.objects.prefetch_related("blood_types_needed", "bookings")

    def resolve_blood_types(self, info):
        return BloodType.objects.all()


class CreateContactMessage(graphene.Mutation):
    """Same validation as the Contact page: the data goes through ContactForm."""
    class Arguments:
        name = graphene.String(required=True)
        email = graphene.String(required=True)
        subject = graphene.String(required=True)
        message = graphene.String(required=True)

    ok = graphene.Boolean()
    errors = graphene.List(graphene.String)

    def mutate(self, info, **data):
        form = ContactForm(data)
        if not form.is_valid():
            return CreateContactMessage(
                ok=False, errors=[f"{field}: {msg}" for field, msgs in form.errors.items() for msg in msgs])
        form.save()
        return CreateContactMessage(ok=True, errors=[])


class UpdateRequestStatus(graphene.Mutation):
    """Owner-only: change one of your own requests to open / matched / fulfilled."""
    class Arguments:
        id = graphene.ID(required=True)
        status = graphene.String(required=True)

    ok = graphene.Boolean()
    request = graphene.Field(BloodRequestType)

    def mutate(self, info, id, status):
        user = info.context.user
        if not user.is_authenticated:
            raise Exception("Please log in first.")
        req = BloodRequest.objects.filter(pk=id).first()
        if req is None:
            raise Exception("Request not found.")
        if req.requester_id != user.id:
            raise Exception("You can only change your own requests.")
        if status not in dict(BloodRequest.STATUS_CHOICES):
            raise Exception("Status must be open, matched or fulfilled.")
        req.status = status
        req.save(update_fields=["status"])
        return UpdateRequestStatus(ok=True, request=req)


class Mutation(graphene.ObjectType):
    create_contact_message = CreateContactMessage.Field()
    update_request_status = UpdateRequestStatus.Field()


schema = graphene.Schema(query=Query, mutation=Mutation)

"""Sujith Chitram: Django REST Framework serializers (Week 7: REST APIs with DRF).

A ModelSerializer turns a BloodRequest into JSON and validates incoming JSON
the same way a ModelForm validates a POSTed form. Phone numbers and emails are
never part of the output.
"""
from rest_framework import serializers

from .models import BloodRequest, BloodType


class BloodTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = BloodType
        fields = ["id", "name", "slug"]


class BloodRequestSerializer(serializers.ModelSerializer):
    # show the blood type as "O-" instead of its id; accept "O-" on input too
    blood_type = serializers.SlugRelatedField(slug_field="name", queryset=BloodType.objects.all())
    requester = serializers.ReadOnlyField(source="requester.username")
    url = serializers.SerializerMethodField()

    class Meta:
        model = BloodRequest
        fields = ["id", "url", "patient", "blood_type", "hospital", "city", "units",
                  "urgency", "status", "notes", "requester", "created_at"]
        read_only_fields = ["id", "requester", "created_at"]

    def get_url(self, obj):
        request = self.context.get("request")
        path = obj.get_absolute_url()
        return request.build_absolute_uri(path) if request else path

    def validate_patient(self, value):
        if len(value.strip()) < 2:
            raise serializers.ValidationError("Please enter the patient's name or a short title.")
        return value.strip()

    def validate_city(self, value):
        return value.strip().title()

from rest_framework import serializers

from apps.accounts.models import Specialty, User, UserRole


class OTPRequestSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=11)


class OTPVerifySerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=11)
    code = serializers.CharField(min_length=6, max_length=6)


class PasswordLoginSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=11)
    password = serializers.CharField(write_only=True)


class UserSummarySerializer(serializers.ModelSerializer):
    specialty = serializers.SerializerMethodField()
    university_major = serializers.SerializerMethodField()
    university_name = serializers.SerializerMethodField()
    national_id = serializers.SerializerMethodField()
    alocom_link = serializers.SerializerMethodField()
    bio = serializers.SerializerMethodField()
    head_advisor_name = serializers.SerializerMethodField()

    def _staff(self, obj):
        return getattr(obj, "staff_profile", None)

    def get_specialty(self, obj):
        sp = self._staff(obj)
        return sp.specialty if sp else None

    def get_university_major(self, obj):
        sp = self._staff(obj)
        return sp.university_major if sp else ""

    def get_university_name(self, obj):
        sp = self._staff(obj)
        return sp.university_name if sp else ""

    def get_national_id(self, obj):
        sp = self._staff(obj)
        return sp.national_id if sp else ""

    def get_alocom_link(self, obj):
        sp = self._staff(obj)
        return sp.alocom_link if sp else ""

    def get_bio(self, obj):
        sp = self._staff(obj)
        return sp.bio if sp else ""

    def get_head_advisor_name(self, obj):
        sp = self._staff(obj)
        spec = sp.specialty if sp else None
        if not spec:
            return None
        head = (
            User.objects.active()
            .filter(role=UserRole.HEAD_ADVISOR, staff_profile__specialty=spec)
            .order_by("created_at")
            .first()
        )
        return (head.full_name or head.phone) if head else None

    class Meta:
        model = User
        fields = (
            "id",
            "phone",
            "full_name",
            "role",
            "specialty",
            "university_major",
            "university_name",
            "national_id",
            "alocom_link",
            "bio",
            "head_advisor_name",
        )


class StaffCreateSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=11)
    full_name = serializers.CharField(max_length=150)
    role = serializers.ChoiceField(choices=UserRole.choices)
    specialty = serializers.ChoiceField(choices=Specialty.choices, required=False, allow_null=True)
    password = serializers.CharField(write_only=True, required=False, min_length=8)
    max_capacity = serializers.IntegerField(required=False, default=50, min_value=1)
    university_major = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    university_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    national_id = serializers.CharField(max_length=10, required=False, allow_blank=True, default="")


class StaffUpdateSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150, required=False, allow_blank=False)
    phone = serializers.CharField(max_length=11, required=False, allow_blank=False)
    specialty = serializers.ChoiceField(choices=Specialty.choices, required=False, allow_null=True)
    university_major = serializers.CharField(max_length=120, required=False, allow_blank=True)
    university_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    national_id = serializers.CharField(max_length=10, required=False, allow_blank=True)
    alocom_link = serializers.URLField(max_length=300, required=False, allow_blank=True)
    bio = serializers.CharField(required=False, allow_blank=True)
    max_capacity = serializers.IntegerField(required=False, min_value=1)




class ChangePasswordSerializer(serializers.Serializer):
    new_password = serializers.CharField(write_only=True, min_length=6)
    confirm_password = serializers.CharField(write_only=True, min_length=6)

    def validate(self, attrs):
        if attrs["new_password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": "رمز جدید و تکرار آن یکسان نیستند."})
        return attrs

class UpdateMyProfileSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150, required=False, allow_blank=False)
    specialty = serializers.ChoiceField(choices=Specialty.choices, required=False, allow_null=True)
    university_major = serializers.CharField(max_length=120, required=False, allow_blank=True)
    university_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    national_id = serializers.CharField(max_length=10, required=False, allow_blank=True)
    alocom_link = serializers.URLField(max_length=300, required=False, allow_blank=True)
    bio = serializers.CharField(required=False, allow_blank=True)

from rest_framework import serializers
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.templatetags.static import static
from .models import *

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name']

class AdminUserSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    phone_number = serializers.SerializerMethodField()
    address = serializers.SerializerMethodField()
    is_deleted = serializers.SerializerMethodField()
    deleted_at = serializers.SerializerMethodField()
    restore_until = serializers.SerializerMethodField()
    profile_full_name = serializers.CharField(write_only=True, required=False, allow_blank=True)
    profile_phone_number = serializers.CharField(write_only=True, required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, required=False, min_length=8)

    class Meta:
        model = User
        fields = [
            'id', 'username', 'email', 'first_name', 'last_name',
            'full_name', 'phone_number', 'address', 'profile_full_name',
            'profile_phone_number', 'password', 'is_active', 'is_staff',
            'is_superuser', 'date_joined', 'is_deleted', 'deleted_at',
            'restore_until',
        ]
        read_only_fields = ['id', 'date_joined']

    def validate_password(self, value):
        validate_password(value)
        return value

    def get_full_name(self, user):
        profile = getattr(user, 'profile', None)
        return profile.full_name if profile else user.get_full_name()

    def get_phone_number(self, user):
        profile = getattr(user, 'profile', None)
        return profile.phone_number if profile else ''

    def get_address(self, user):
        profile = getattr(user, 'profile', None)
        return profile.address if profile else ''

    def get_deletion(self, user):
        try:
            return user.deletion
        except UserDeletion.DoesNotExist:
            return None

    def get_is_deleted(self, user):
        return self.get_deletion(user) is not None

    def get_deleted_at(self, user):
        deletion = self.get_deletion(user)
        return deletion.deleted_at if deletion else None

    def get_restore_until(self, user):
        deletion = self.get_deletion(user)
        return deletion.restore_until if deletion else None

    def create(self, validated_data):
        password = validated_data.pop('password', None)
        if not password:
            raise serializers.ValidationError({'password': 'A password is required for a new account.'})
        full_name = validated_data.pop('profile_full_name', '')
        phone_number = validated_data.pop('profile_phone_number', '')
        user = User.objects.create_user(password=password, **validated_data)
        UserProfile.objects.create(
            user=user,
            full_name=full_name or user.username,
            phone_number=phone_number,
        )
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        full_name = validated_data.pop('profile_full_name', None)
        phone_number = validated_data.pop('profile_phone_number', None)
        user = super().update(instance, validated_data)
        if password:
            user.set_password(password)
            user.save(update_fields=['password'])
        if full_name is not None or phone_number is not None:
            profile, _ = UserProfile.objects.get_or_create(
                user=user,
                defaults={'full_name': full_name or user.username},
            )
            if full_name is not None:
                profile.full_name = full_name or user.username
            if phone_number is not None:
                profile.phone_number = phone_number
            profile.save()
        return user

class StoreConfigurationSerializer(serializers.Serializer):
    maintenance_mode = serializers.BooleanField()
    maintenance_message = serializers.CharField(allow_blank=False)

class UserProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    
    class Meta:
        model = UserProfile
        fields = '__all__'

class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = '__all__'

class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = '__all__'

class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    
    class Meta:
        model = Product
        fields = '__all__'

class CartSerializer(serializers.ModelSerializer):
    product_details = ProductSerializer(source='product', read_only=True)
    product_id = serializers.IntegerField(write_only=True)
    
    class Meta:
        model = Cart
        fields = ['cart_id', 'user', 'product', 'product_id', 'product_details', 'quantity', 'price', 'status', 'created_at']
        read_only_fields = ['cart_id', 'user', 'price', 'created_at']

class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = '__all__'
        read_only_fields = ['transaction_ref']

class OrderSerializer(serializers.ModelSerializer):
    payment_method = serializers.SerializerMethodField()
    bank_name = serializers.SerializerMethodField()
    payment_display_image = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = '__all__'

    def get_payment_method(self, obj):
        if not obj.payment:
            return ''
        return obj.payment.payment_method

    def get_bank_name(self, obj):
        if not obj.payment:
            return ''
        return obj.payment.bank_name

    def get_payment_display_image(self, obj):
        if obj.payment and obj.payment.payment_method == Payment.Method.CHAPA:
            return static('api/chapa-payment.svg')
        if obj.payment_image:
            return obj.payment_image.url
        if obj.payment and obj.payment.payment_image:
            return obj.payment.payment_image.url
        return ''

    def validate(self, attrs):
        status_value = attrs.get('status', getattr(self.instance, 'status', ''))
        if status_value.lower() == 'cancelled':
            reason = attrs.get(
                'cancellation_reason',
                getattr(self.instance, 'cancellation_reason', ''),
            )
            if not reason or not reason.strip():
                raise serializers.ValidationError({
                    'cancellation_reason': 'A cancellation reason is required.'
                })
        return attrs

class BankSerializer(serializers.ModelSerializer):
    class Meta:
        model = Bank
        fields = '__all__'

class MessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source='sender.username', read_only=True)
    receiver_name = serializers.CharField(source='receiver.username', read_only=True)
    sender_full_name = serializers.SerializerMethodField()
    receiver_full_name = serializers.SerializerMethodField()
    sender_is_staff = serializers.BooleanField(source='sender.is_staff', read_only=True)
    receiver_is_staff = serializers.BooleanField(source='receiver.is_staff', read_only=True)
    
    class Meta:
        model = Message
        fields = [
            'message_id', 'sender', 'receiver', 'message', 'is_read', 'created_at',
            'sender_name', 'receiver_name', 'sender_full_name', 'receiver_full_name',
            'sender_is_staff', 'receiver_is_staff',
        ]
        read_only_fields = ['message_id', 'is_read', 'created_at']

    def get_sender_full_name(self, message):
        return self._get_full_name(message.sender)

    def get_receiver_full_name(self, message):
        return self._get_full_name(message.receiver)

    @staticmethod
    def _get_full_name(user):
        profile = getattr(user, 'profile', None)
        return (profile.full_name if profile else '') or user.get_full_name() or user.username

class ChapaInitializeSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200)
    phone_number = serializers.CharField(max_length=15)
    address = serializers.CharField()

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('Enter the name for the delivery.')
        return value

    def validate_phone_number(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('Enter a phone number for the delivery.')
        return value

    def validate_address(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('Enter a delivery address.')
        return value

class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField()
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    full_name = serializers.CharField()
    phone_number = serializers.CharField()
    
    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("This username is already taken. Please choose another.")
        return value
    
    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("This email is already registered.")
        return value
    
    def validate_password(self, value):
        if len(value) < 8:
            raise serializers.ValidationError("Password must be at least 8 characters long.")
        return value
    
    def validate_phone_number(self, value):
        if len(value) < 10:
            raise serializers.ValidationError("Please enter a valid phone number.")
        return value
    
    def create(self, validated_data):
        full_name = validated_data.pop('full_name')
        phone_number = validated_data.pop('phone_number')
        
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password']
        )
        
        UserProfile.objects.create(
            user=user,
            full_name=full_name,
            phone_number=phone_number
        )
        
        return user
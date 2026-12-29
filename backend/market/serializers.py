from datetime import timedelta
from django.utils import timezone
from rest_framework import serializers
from .models import User, Session, Booking
from .storage import image_url

def owned_key(value, user):
    if value and not value.startswith(f'users/{user.pk}/'):
        raise serializers.ValidationError('Use an image uploaded by this account.')
    return value

class ProfileSerializer(serializers.ModelSerializer):
    avatar_url = serializers.SerializerMethodField()
    class Meta:
        model = User
        fields = ['id','display_name','avatar_key','avatar_url','role']
        read_only_fields = ['id','role','avatar_url']
    def get_avatar_url(self, obj): return image_url(obj.avatar_key)
    def validate_avatar_key(self, value): return owned_key(value, self.context['request'].user)

class SessionSerializer(serializers.ModelSerializer):
    creator_name = serializers.CharField(source='creator.display_name', read_only=True)
    creator_id = serializers.IntegerField(read_only=True)
    image_url = serializers.SerializerMethodField()
    seats_left = serializers.SerializerMethodField()
    class Meta:
        model = Session
        fields = ['id','title','description','category','starts_at','duration_minutes','capacity','price_cents',
                  'image_key','image_url','published','creator_id','creator_name','seats_left']
        read_only_fields = ['id','creator_id','creator_name','image_url','seats_left']
        extra_kwargs = {'capacity':{'min_value':1,'max_value':1000},'duration_minutes':{'min_value':5,'max_value':480},
                        'price_cents':{'min_value':0,'max_value':1000000}}
    def get_image_url(self,obj): return image_url(obj.image_key)
    def get_seats_left(self,obj):
        if hasattr(obj,'occupied'): return max(0,obj.capacity-obj.occupied)
        from .services import occupied
        return max(0,obj.capacity-occupied(obj))
    def validate_price_cents(self,value):
        if 0 < value < 50:
            raise serializers.ValidationError('Use 0 for a free session, or at least 50 cents (the Stripe minimum).')
        return value
    def validate_image_key(self,value): return owned_key(value,self.context['request'].user)
    def validate(self,attrs):
        start = attrs.get('starts_at')
        if start and self.instance:
            # Browser datetime inputs have minute precision; the same minute is not a change.
            current = self.instance.starts_at
            if start.replace(second=0,microsecond=0) == current.replace(second=0,microsecond=0):
                del attrs['starts_at']
                start = None
        if start and start <= timezone.now()+timedelta(minutes=5):
            raise serializers.ValidationError({'starts_at':'Choose a time at least five minutes in the future.'})
        return attrs

class BookingSerializer(serializers.ModelSerializer):
    session = SessionSerializer(read_only=True)
    status = serializers.SerializerMethodField()
    class Meta:
        model = Booking
        fields = ['id','session','status','amount_cents','hold_until','created_at']
    def get_status(self,obj):
        return 'expired' if obj.status=='pending' and obj.hold_until <= timezone.now() else obj.status

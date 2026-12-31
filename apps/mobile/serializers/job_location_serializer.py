from rest_framework import serializers


class AddJobLocationSerializer(serializers.Serializer):
    """Valide les données d'ajout d'un emplacement à un job depuis le mobile."""

    # max_length : taille de Location.location_reference
    location_reference = serializers.CharField(max_length=30, trim_whitespace=True)
    assignment_id = serializers.IntegerField(min_value=1)

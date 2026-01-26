from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from .models import Agent
from .serializers import AgentSerializer


@api_view(["GET"])
def health_check(request):
    return Response({
        "status": "ok",
        "service": "control-plane",
        "message": "AutoRAG control plane is running"
    })

@api_view(["GET", "POST"])
def agents_list_create(request):

    if request.method == "GET":
        agents = Agent.objects.filter(owner=request.user)
        serializer = AgentSerializer(agents, many=True)
        return Response(serializer.data)

    if request.method == "POST":
        serializer = AgentSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(owner=request.user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
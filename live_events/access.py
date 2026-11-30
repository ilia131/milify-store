def broadcast_artist(user):
    """The existing Artist relationship authorizes broadcasting."""
    if user.is_authenticated and user.is_active:
        return getattr(user, "artist_profile", None)
    return None

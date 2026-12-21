def enable_back_button(request):
    from_path = request.GET.get('from')

    if from_path:
        # make it easy for a user to return from looking at a user profile
        return any(app in from_path for app in ('services', 'chat'))
    return False

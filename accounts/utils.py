from .models import Rating
from django.db.models import Count, Q

def get_reviews(user):
    # Fetch highlighted reviews
    highlighted_reviews = (
        Rating.objects.filter(rated_user=user, is_highlighted=True)
        .annotate(helpful_count=Count('helpfulness_votes', filter=Q(helpfulness_votes__is_helpful=True)),
                  unhelpful_count=Count('helpfulness_votes', filter=Q(helpfulness_votes__is_helpful=False)))
        .annotate(net_helpfulness=Count('helpfulness_votes', filter=Q(helpfulness_votes__is_helpful=True)) - 
                  Count('helpfulness_votes', filter=Q(helpfulness_votes__is_helpful=False)))
        .order_by('-net_helpfulness')
    )

    # Fetch unhighlighted reviews
    unhighlighted_reviews = (
        Rating.objects.filter(rated_user=user, is_highlighted=False)
        .annotate(helpful_count=Count('helpfulness_votes', filter=Q(helpfulness_votes__is_helpful=True)),
                  unhelpful_count=Count('helpfulness_votes', filter=Q(helpfulness_votes__is_helpful=False)))
        .annotate(net_helpfulness=Count('helpfulness_votes', filter=Q(helpfulness_votes__is_helpful=True)) - 
                  Count('helpfulness_votes', filter=Q(helpfulness_votes__is_helpful=False)))
        .order_by('-net_helpfulness')
    )

    # If there are no highlighted reviews, take the top 2 from unhighlighted
    if not highlighted_reviews.exists():
        # Check if there are unhighlighted reviews
        unhighlighted_list = list(unhighlighted_reviews)
        if unhighlighted_list:
            highlighted_reviews = unhighlighted_list[:2]  # Take top 2 unhighlighted reviews
            unhighlighted_reviews = unhighlighted_list[2:]  # Exclude the top 2 from unhighlighted list

    return highlighted_reviews, unhighlighted_reviews

def rating_to_stars(average_rating):
    points = int(average_rating*2)
    stars = [0] * 5
    for i in range(5):
        if points >= 2:
            stars[i] = 2
            points -= 2
        elif points == 1:
            stars[i] = 1
            break
        else:
            break

    return stars
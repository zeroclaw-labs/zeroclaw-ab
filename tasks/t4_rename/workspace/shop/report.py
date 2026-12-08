from shop import users


def owners(orders):
    return [users.get_user(o["user_id"]) for o in orders]

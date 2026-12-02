from .repositories import save_user


def create_user_account(user):
    if not user.username or not user.password:
        raise ValueError('Username and password are required.')
    return save_user(user)

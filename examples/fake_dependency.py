import fastjsonvalidator


def check(data):
    return fastjsonvalidator.validate(data)

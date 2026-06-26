class NotYetPersisted(Exception):
    """Exception to raise when a commit or refresh is still required on one entity"""

    pass

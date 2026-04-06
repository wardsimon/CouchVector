import pycouchdb

from couchvector.services.content_parser import ContentParser
from couchvector.settings import settings


def get_couch():
    """
    Create a CouchDB database handle and matching ContentParser.
    Called at runtime to avoid import-time connections.
    """
    couch = pycouchdb.Server(settings.couchdb_url)
    database = couch.database(settings.couchdb.database)
    parser = ContentParser(database)
    return database, parser

import sqlite3
import os

orig_db_path = "/home/simon/Zotero/zotero.sqlite"
working_db_path = "/tmp/zotero.sqlite"
storage_path = "/home/simon/Zotero/storage"

os.system(f"cp {orig_db_path} {working_db_path}")

con = sqlite3.connect("/tmp/zotero.sqlite")
cur = con.cursor()

def GetCollections(db_cur) :
    # Entrypoint for getting data from zotero, define all classes here s.t.
    # they can only be constructed from a call to GetCollection.

    class Item :
        def __init__(self, itemID) :
            self._itemID = itemID
        def fields(self) :
            md = {}
            # append field-metadata
            for row in cur.execute(f"select fieldName,value from itemData inner join itemDataValues on itemData.valueID = itemDataValues.valueID inner join fields on itemData.fieldID = fields.fieldID where itemData.itemID = {self._itemID};").fetchall() :
                md[row[0]] = row[1]
            return md
        def creators(self) :
            return list(map(lambda row: row[0] + " " + row[1], cur.execute(f"select firstName,lastName from itemCreators inner join creators on itemCreators.creatorID = creators.creatorID where itemCreators.itemID = {self._itemID} order by orderIndex asc;").fetchall()))
        def attachment(self) :
            # assume only one attachment
            res = cur.execute(f"select key,path from itemAttachments inner join items on itemAttachments.itemID = items.itemID where itemAttachments.parentItemID={self._itemID} and contentType in ('application/pdf', 'application/epub+zip')").fetchone()
            if(res != None) :
                assert(res[1][0:8] == "storage:")
                return f"{storage_path}/{res[0]}/{res[1][8:]}"
            return None

    class Collection :
        def __init__(self, collectionID, collectionName) :
            self._collectionID = collectionID
            self._collectionName = collectionName
        def items(self) :
            # filter out items whose itemID occurs in deletedItems!
            return list(map(lambda row: Item(row[0]), db_cur.execute(f'''
                select
                    items.itemID
                from
                    collections
                inner join
                    collectionItems on collections.collectionID = collectionItems.collectionID
                inner join
                    items on collectionItems.itemID = items.itemID
                where collections.collectionID = {self._collectionID} and items.itemID not in (select itemID from deletedItems);
            ''').fetchall()))

    return list(map(lambda row: Collection(row[0], row[1]), db_cur.execute("select collectionID, collectionName from collections;").fetchall()))

# make sure these exist.
def check(i) :
    os.stat(i.attachment())

list(map(check, GetCollections(cur)[4].items()))

#!/usr/bin/env python3

import sqlite3
import os
from fusetree import LinkFS, FSNode
import sys

orig_db_path = "/mnt/zotero/zotero.sqlite"
working_db_path = "/tmp/zotero.sqlite"
storage_path = "/mnt/zotero/storage"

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
        def authors(self) :
            # creatorType 8: author
            return list(map(lambda row: (row[0] + " " + row[1]).strip(), cur.execute(f"select firstName,lastName from itemCreators inner join creators on itemCreators.creatorID = creators.creatorID where itemCreators.itemID = {self._itemID} and creatorTypeID = 8 order by orderIndex asc;").fetchall()))

        def translators(self) :
            # creatorType 11: translator
            return list(map(lambda row: row[0] + " " + row[1], cur.execute(f"select firstName,lastName from itemCreators inner join creators on itemCreators.creatorID = creators.creatorID where itemCreators.itemID = {self._itemID} and creatorTypeID = 11 order by orderIndex asc;").fetchall()))

        def attachment(self) :
            # assume only one attachment
            res = cur.execute(f"select key,path,contentType from itemAttachments inner join items on itemAttachments.itemID = items.itemID where itemAttachments.parentItemID={self._itemID} and contentType in ('application/pdf', 'application/epub+zip') and items.itemID not in (select itemID from deletedItems)").fetchone()
            if(res != None) :
                assert(res[1][0:8] == "storage:")
                return (f"{storage_path}/{res[0]}/{res[1][8:]}", "pdf" if res[2] == "application/pdf" else "epub")
            return None

    class Collection :
        def __init__(self, collectionID, collectionName) :
            self._collectionID = collectionID
            self.name = collectionName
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

    collections = {}
    for row in db_cur.execute("select collectionID, collectionName from collections;").fetchall() :
        collections[row[1]] = Collection(row[0], row[1])
    return collections

os.system(f"cp {orig_db_path} {working_db_path}")

con = sqlite3.connect(working_db_path)
cur = con.cursor()
collections = GetCollections(cur)

linkfs = LinkFS()

for item in collections["Leisure"].items() + collections["Documentation"].items() :
    attachment = item.attachment()
    fields = item.fields()
    authors = item.authors()
    translators = item.translators()

    if attachment == None :
        print(f"Could not find attachment for {fields["title"]}")
        continue

    author_comp = ""
    author_comp += item.authors()[0]
    if len(translators) > 0 :
        author_comp += " translated by " + translators[0]

    fname_comp = ""
    if "series" in fields and "seriesNumber" in fields :
        fname_comp += f"[{fields["series"]} Volume {fields["seriesNumber"]}] "
    fname_comp += item.fields()["title"]

    link_target, filetype = attachment
    linkfs.add_link(["Library", author_comp, fname_comp + "." + filetype], link_target)

for item in collections["Clarkesworld"].items() :
    attachment = item.attachment()
    fields = item.fields()
    authors = item.authors()
    translators = item.translators()

    if attachment == None :
        print(f"Could not find attachment for {fields["title"]}")
        continue

    author_comp = ""
    author_comp += item.authors()[0]
    if len(translators) > 0 :
        author_comp += " translated by " + translators[0]

    fname_comp = ""
    if "series" in fields and "seriesNumber" in fields :
        fname_comp += f"[{fields["series"]} Volume {fields["seriesNumber"]}] "
    fname_comp += item.fields()["title"]

    link_target, filetype = attachment
    linkfs.add_link(["Library", "Clarkesworld", fname_comp + "." + filetype], link_target)

for item in collections["Kim"].items() :
    attachment = item.attachment()
    fields = item.fields()
    authors = item.authors()
    translators = item.translators()

    if attachment == None :
        print(f"Could not find attachment for {fields["title"]}")
        continue

    author_comp = ""
    author_comp += item.authors()[0]
    if len(translators) > 0 :
        author_comp += " translated by " + translators[0]

    fname_comp = ""
    if "series" in fields and "seriesNumber" in fields :
        fname_comp += f"[{fields["series"]} Volume {fields["seriesNumber"]}] "
    fname_comp += item.fields()["title"]

    link_target, filetype = attachment
    linkfs.add_link(["Kim-Library", author_comp, fname_comp + "." + filetype], link_target)

def collapse_single_dir(node) :
    keys = list(node.children.keys())
    i = 0
    while True :
        if i >= len(keys) :
            break
        k = keys[i]
        v = node.children[k]
        if not isinstance(v, FSNode) :
            i += 1
            continue
        if len(v.children) == 1 :
            child_entry = list(v.children.items())[0]
            del node.children[k]
            node.children[k + " - " + child_entry[0]] = child_entry[1]
            keys[i] = k + " - " + child_entry[0]

            # don't increment i, repeat newly inserted key!
            continue
        collapse_single_dir(v)
        i += 1

collapse_single_dir(linkfs.get_root().children["Library"])
collapse_single_dir(linkfs.get_root().children["Kim-Library"])

def add_from_title(path, items) :
    for item in items :
        attachment = item.attachment()
        fields = item.fields()

        if attachment == None :
            print(f"Could not find attachment for {fields["title"]}")
            continue

        fname_comp = ""
        fname_comp += item.fields()["title"]

        link_target, filetype = attachment
        linkfs.add_link([path, fname_comp + "." + filetype], link_target)

add_from_title("cuora", collections["cuora"].items())
add_from_title("dromaius", collections["dromaius"].items())
add_from_title("Master", collections["Master"].items())

mountpoint = os.path.abspath(sys.argv[1])
linkfs.initialize_fuse(mountpoint)

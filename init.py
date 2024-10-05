#!/usr/bin/python3

import sqlite3
import os, stat, errno
import fuse
from fuse import Fuse
fuse.fuse_python_api = (0, 2)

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
        def authors(self) :
            # creatorType 8: author
            return list(map(lambda row: (row[0] + " " + row[1]).strip(), cur.execute(f"select firstName,lastName from itemCreators inner join creators on itemCreators.creatorID = creators.creatorID where itemCreators.itemID = {self._itemID} and creatorTypeID = 8 order by orderIndex asc;").fetchall()))

        def translators(self) :
            # creatorType 11: translator
            return list(map(lambda row: row[0] + " " + row[1], cur.execute(f"select firstName,lastName from itemCreators inner join creators on itemCreators.creatorID = creators.creatorID where itemCreators.itemID = {self._itemID} and creatorTypeID = 11 order by orderIndex asc;").fetchall()))

        def attachment(self) :
            # assume only one attachment
            res = cur.execute(f"select key,path,contentType from itemAttachments inner join items on itemAttachments.itemID = items.itemID where itemAttachments.parentItemID={self._itemID} and contentType in ('application/pdf', 'application/epub+zip')").fetchone()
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

    return list(map(lambda row: Collection(row[0], row[1]), db_cur.execute("select collectionID, collectionName from collections;").fetchall()))

# make sure these exist.
def check(i) :
    os.stat(i.attachment())

def split_path(path) :
    return [i for i in path.split("/") if i != ""]

class FSLeaf :
    def __init__(self, data) :
        self._data = data

    def get_child(self, path_components) :
        assert(len(path_components) == 0)
        return self._data

    def inspect(self, line_prefix = "") :
        print(line_prefix + "leaf -> " + self._data)

class FSNode :
    def __init__(self) :
        self._children = {}

    def set_child(self, path_components, child) :
        if len(path_components) == 1 :
            self._children[path_components[0]] = FSLeaf(child)
        else :
            if not path_components[0] in self._children :
                self._children[path_components[0]] = FSNode()
            self._children[path_components[0]].set_child(path_components[1:], child)

    def get_child(self, path_components) :
        if len(path_components) == 0 :
            # path terminates at a directory.
            return self
        if not path_components[0] in self._children :
            return None
        return self._children[path_components[0]].get_child(path_components[1:])

    def inspect(self, line_prefix = "") :
        for k,v in self._children.items() :
            print(line_prefix + k)
            v.inspect(line_prefix + "    ")

    def simplify(self) :
        keys = list(self._children.keys())
        i = 0
        while True :
            if i >= len(keys) :
                break
            k = keys[i]
            v = self._children[k]
            if not isinstance(v, FSNode) :
                i += 1
                continue
            if len(v._children) == 1 :
                child_entry = list(v._children.items())[0]
                del self._children[k]
                self._children[k + " - " + child_entry[0]] = child_entry[1]
                keys[i] = k + " - " + child_entry[0]

                # don't increment i, repeat newly inserted key!
                continue
            v.simplify()
            i += 1

fs_root = FSNode()

for collection in GetCollections(cur) :
    if collection.name == "Leisure" :
        for item in collection.items() :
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
            fs_root.set_child([collection.name, author_comp, fname_comp + "." + filetype], link_target)

fs_root.simplify()

# fs_root.inspect()

class MyStat(fuse.Stat):
    def __init__(self):
        self.st_mode = 0
        self.st_ino = 0
        self.st_dev = 0
        self.st_nlink = 0
        self.st_uid = 0
        self.st_gid = 0
        self.st_size = 0
        self.st_atime = 0
        self.st_mtime = 0
        self.st_ctime = 0

class HelloFS(Fuse):
    # with root a FSNode
    # def __init__(self, *args, **kw) :
        # self._root = a

    def getattr(self, path):
        st = MyStat()
        path_components = split_path(path)
        node = fs_root.get_child(path_components)

        if isinstance(node, FSNode) :
            st.st_mode = stat.S_IFDIR | 0o755
            st.st_nlink = 2
        elif isinstance(node, str) :
            st.st_mode = stat.S_IFREG | 0o444
            st.st_nlink = 1
            # dummy value
            st.st_size = os.stat(node).st_size
        else :
            return -errno.ENOENT

        return st

    def readdir(self, path, offset):
        path_components = split_path(path)
        node = fs_root.get_child(path_components)

        if not isinstance(node, FSNode) :
            return -errno.ENOENT

        dir_entries = list(node._children.keys())
        dir_entries.insert(1, ".")
        dir_entries.insert(1, "..")
        for c in dir_entries :
            yield fuse.Direntry(c)

    def open(self, path, flags):
        path_components = split_path(path)
        leaf = fs_root.get_child(path_components)
        if leaf == None:
            return -errno.ENOENT

        # only allow opening in O_RDONLY
        accmode = os.O_RDONLY | os.O_WRONLY | os.O_RDWR
        if (flags & accmode) != os.O_RDONLY:
            return -errno.EACCES

    def read(self, path, size, offset):
        path_components = split_path(path)
        leaf = fs_root.get_child(path_components)
        if leaf == None:
            return -errno.ENOENT

        # not great for performance. Maybe just create fd once then cache?
        fd = os.open(leaf, os.O_RDONLY)
        res =  os.pread(fd, size, offset)
        os.close(fd)
        return res

server = HelloFS(version="%prog " + fuse.__version__,
                 usage="a",
                 dash_s_do='setsingle')

server.parse(errex=1)
server.main()

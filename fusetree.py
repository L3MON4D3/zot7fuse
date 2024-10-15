import os, stat, errno
import fuse
from fuse import Fuse, FuseArgs
fuse.fuse_python_api = (0, 2)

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
        self.children = {}

    def set_child(self, path_components, child) :
        if len(path_components) == 1 :
            self.children[path_components[0]] = FSLeaf(child)
        else :
            if not path_components[0] in self.children :
                self.children[path_components[0]] = FSNode()
            self.children[path_components[0]].set_child(path_components[1:], child)

    def get_child(self, path_components) :
        if len(path_components) == 0 :
            # path terminates at a directory.
            return self
        if not path_components[0] in self.children :
            return None
        return self.children[path_components[0]].get_child(path_components[1:])

    def inspect(self, line_prefix = "") :
        for k,v in self.children.items() :
            print(line_prefix + k)
            v.inspect(line_prefix + "    ")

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

def split_path(path) :
    return [i for i in path.split("/") if i != ""]

class FuseImpl(Fuse):
    def __init__(self, root, *args, **kw) :
        self._root = root
        Fuse.__init__(self, *args, **kw)

    def getattr(self, path):
        st = MyStat()
        path_components = split_path(path)
        node = self._root.get_child(path_components)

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
        node = self._root.get_child(path_components)

        if not isinstance(node, FSNode) :
            return -errno.ENOENT

        dir_entries = list(node.children.keys())
        dir_entries.insert(1, ".")
        dir_entries.insert(1, "..")
        for c in dir_entries :
            yield fuse.Direntry(c)

    def open(self, path, flags):
        path_components = split_path(path)
        leaf = self._root.get_child(path_components)
        if leaf == None:
            return -errno.ENOENT

        # only allow opening in O_RDONLY
        accmode = os.O_RDONLY | os.O_WRONLY | os.O_RDWR
        if (flags & accmode) != os.O_RDONLY:
            return -errno.EACCES

    def read(self, path, size, offset):
        path_components = split_path(path)
        leaf = self._root.get_child(path_components)
        if leaf == None:
            return -errno.ENOENT

        # not great for performance. Maybe just create fd once then cache?
        fd = os.open(leaf, os.O_RDONLY)
        res =  os.pread(fd, size, offset)
        os.close(fd)
        return res

class LinkFS :
    def __init__(self) :
        self._root = FSNode()

    def add_link(self, path, link) :
        self._root.set_child(path, link)

    def get_root(self) :
        return self._root

    # reads args passed to calling script.
    def initialize_fuse(self, mountpoint) :
        fa = FuseArgs()
        fa.mountpoint = mountpoint
        server = FuseImpl(
                    self._root,
                    version="%prog " + fuse.__version__,
                    dash_s_do='setsingle',
                    fuse_args=fa)

        server.parse(errex=1)
        id = os.fork()
        if id == 0 :
            server.main()

* p -S python-fuse (https://github.com/libfuse/python-fuse)
* p -S python-pyzotero (https://github.com/urschrei/pyzotero)
  * This does not do what I thought it does, it handles the remote API for cloud
    sync (or something like that)

# Investigation of zotero.sqlite 
* .tables for all tables in some database
* .schema <table> to view columns
* `collections` has all Books, etc.
* `items` seems to store all books/papers etc.
* `collectionItems` maps `colletionID` to `itemID`
* `itemData` maps `itemID` and `fieldID` to `valueID` (represents metadata of
  some item)
* `itemAttachments` stores all attachements and what `parentItemID` they are attached
  to (and how? look into linkMode) + contentType, which should be
  application/pdf or application/epub+zip. Have to reconstruct path from `key` in
  item and `path` from attachment
* `itemCreators` maps creator of some item to the `creatorID`, find name via
  `creators`

* take care with itemID and parentItemID in itemAttachments: itemID has the
  correct key, and parentItemID the metadata

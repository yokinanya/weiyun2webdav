from weiyun2webdav.dav_xml import multistatus_for_listing
from weiyun2webdav.models import DirectoryListing, DirEntry, FileEntry


def _listing() -> DirectoryListing:
    return DirectoryListing(
        path="/docs",
        parent_key="p1",
        dirs=(DirEntry("nested", "d1", "p1", 0, 0),),
        files=(FileEntry("a.txt", "f1", "p1", 12, 0, 1000),),
    )


def test_webdav_multistatus_contains_collection_and_file() -> None:
    xml = multistatus_for_listing("/dav", _listing())
    assert "<D:multistatus" in xml
    assert "<D:href>/dav/docs/nested</D:href>" in xml
    assert "<D:getcontentlength>12</D:getcontentlength>" in xml

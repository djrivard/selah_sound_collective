// Written by build.py from data/site.json ("shop"). Edit prices there, not here.
export const CONFIG = {
  "paypalClientId": "BAA8QlrVjG8Pt53un-ZZdBGzaDxT2mXxay5YVXBID8SMCH3xYX_PU0X-XIYEEPQ_dPqIUR6Jmc496cMq_s",
  "paypalEnv": "live",
  "currency": "CAD",
  "products": {
    "ot": {
      "name": "Old Testament Collection",
      "price": 65,
      "covers": "ot"
    },
    "nt": {
      "name": "New Testament Collection",
      "price": 45,
      "covers": "nt"
    },
    "all": {
      "name": "Complete Collection",
      "price": 85,
      "covers": "all"
    },
    "set": {
      "name": "Complete Collection on USB or MP3 discs",
      "price": 95,
      "covers": "all",
      "physical": true
    },
    "book": {
      "name": "The Book of Lyrics",
      "price": 10,
      "covers": "book"
    },
    "song": {
      "name": "Single song",
      "price": 1.5,
      "covers": "song"
    }
  },
  "formats": {
    "usb": "USB stick",
    "mp3cd": "MP3 discs"
  },
  "shipping": {
    "ca": 15,
    "intl": 25
  },
  "book": {
    "title": "The Book of Lyrics",
    "songs": 253,
    "pages": 282,
    "files": {
      "pdf": {
        "key": "selah-book-of-lyrics.pdf",
        "file": "Selah Sound Collective - The Book of Lyrics.pdf",
        "size": 20476675
      },
      "epub": {
        "key": "selah-book-of-lyrics.epub",
        "file": "Selah Sound Collective - The Book of Lyrics.epub",
        "size": 15412931
      }
    }
  }
};

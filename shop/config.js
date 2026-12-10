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
      "price": 85,
      "covers": "all",
      "physical": true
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
  }
};

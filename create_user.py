from getpass import getpass

from pymongo.errors import DuplicateKeyError, PyMongoError

from database.connection import Database
from database.users import UserService


def main():
    username = input("İlk yönetici (mevcut kullanıcı adı): ").strip()
    password = getpass("Şifre: ")
    if password != getpass("Şifreyi tekrar girin: "):
        print("Şifreler eşleşmedi.")
        return

    database = Database()
    try:
        service = UserService(database.users)
        service.setup_admin(username, password)
        print("Yönetici hesabı hazır.")
    except ValueError as error:
        print(error)
    except DuplicateKeyError:
        print("Bu kullanıcı adı zaten kayıtlı.")
    except PyMongoError:
        print("Kayıt başarısız. MongoDB bağlantısını ve users koleksiyonunu kontrol edin.")
    finally:
        database.close_connection()


if __name__ == "__main__":
    main()

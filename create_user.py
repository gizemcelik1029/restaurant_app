from getpass import getpass

from pymongo.errors import DuplicateKeyError, PyMongoError

from database.connection import Database
from database.users import UserService


def main():
    username = input("Kullanıcı adı: ").strip()
    password = getpass("Şifre: ")
    if password != getpass("Şifreyi tekrar girin: "):
        print("Şifreler eşleşmedi.")
        return

    database = Database()
    try:
        service = UserService(database.users)
        service.create_user(username, password)
        print("Kullanıcı oluşturuldu.")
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

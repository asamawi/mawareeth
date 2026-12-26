from django.contrib.auth.models import User
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext as _
from polymorphic.managers import PolymorphicManager, PolymorphicQuerySet
from polymorphic.models import PolymorphicModel


def NON_POLYMORPHIC_CASCADE(collector, field, sub_objs, using):
    return models.CASCADE(collector, field, sub_objs.non_polymorphic(), using)


class CascadeDeletePolymorphicQuerySet(PolymorphicQuerySet):
    """
    Patch the QuerySet to call delete on the non_polymorphic QuerySet, avoiding models.deletion.Collector typing problem

    Based on workarounds proposed in: https://github.com/django-polymorphic/django-polymorphic/issues/229
    See also: https://github.com/django-polymorphic/django-polymorphic/issues/34,
              https://github.com/django-polymorphic/django-polymorphic/issues/84
    Related Django ticket: https://code.djangoproject.com/ticket/23076
    """
    def delete(self):
        if not self.polymorphic_disabled:
            return self.non_polymorphic().delete()
        else:
            return super().delete()


class CascadeDeletePolymorphicManager(PolymorphicManager):
    queryset_class = CascadeDeletePolymorphicQuerySet


class Person(PolymorphicModel):
    non_polymorphic = CascadeDeletePolymorphicManager()

    class Meta:
        base_manager_name = 'non_polymorphic'
    """Person Class"""
    GENDER_CHOICES = (
        ('M', 'Male'),
        ('F', 'Female'),
    )
    sex = models.CharField(max_length=1, choices=GENDER_CHOICES,null=False,blank=True)
    first_name = models.CharField(max_length=200,blank=True)
    last_name = models.CharField(max_length=200,blank=True)
    parents = models.ForeignKey('Marriage',null=True, on_delete=models.SET_NULL, blank=True)

    def add_father(self, father):
        if self.parents and self.parents.male:
            raise _("father already exist")
        else:
            #check for parents
            if self.parents is None:
                self.parents = Marriage.objects.create()

            self.parents.add_male(father)
            self.save()

            return father
    def add_mother(self, mother):
        if self.parents and self.parents.female:
            raise _("Mother already exist")
        else:
            #check for parents
            if self.parents is None:
                self.parents = Marriage.objects.create()

            self.parents.add_female(mother)
            self.save()
            return mother

    def add_husband(self, husband):
        #check for existing marriages
        if self.male_marriages.count() == 0:
            m = Marriage.objects.create()
            m.add_male(husband)
            m.add_female(self)
            return m
        else:
             raise _("Husband already exist")

    def add_wife(self, wife):
        #check for existing marriages
        if self.female_marriages.count() < 4:
            m = Marriage.objects.create()
            m.add_male(self)
            m.add_female(wife)
            return m
        else:
            raise _("Can't have more than 4 wives")

    def add_daughter(self, daughter, mother, father):

        #check if person is a male
        if self.sex == 'M':
            #check for marriages
            if self.male_marriages.count() != 0:
                daughter.parents=Marriage.objects.filter(male=self, female=mother).first() or Marriage.objects.create(male=self, female=mother)
            else:
                daughter.parents=Marriage.objects.create()
                daughter.parents.add_male(self)
                daughter.parents.add_female(mother)

        elif self.sex == 'F':
            if self.female_marriages.count() != 0:
                daughter.parents=Marriage.objects.get(female=self, male=father)
            else:
                daughter.parents=Marriage.objects.create()
                daughter.parents.add_male(father)
                daughter.parents.add_female(self)

    def add_son(self, son, mother, father):

        #check if person is a male
        if self.sex == 'M':
            #check for marriages
            if self.male_marriages.count() != 0:
                son.parents=Marriage.objects.filter(male=self, female=mother).first() or Marriage.objects.create(male=self, female=mother)
            else:
                son.parents=Marriage.objects.create()
                son.parents.add_male(self)
                son.parents.add_female(mother)

        elif self.sex == 'F':
            if self.female_marriages.count() != 0:
                son.parents=Marriage.objects.get(female=self, male=father)
            else:
                son.parents=Marriage.objects.create()
                son.parents.add_male(father)
                son.parents.add_female(self)

    def add_brother(self, brother):
        brother.parents=self.parents
        brother.save()

    def add_sister(self, sister):
        sister.parents=self.parents
        sister.save()

    def add_grandFather(self, grandFather):
        if self.parents and self.parents.male:
            self.parents.male.add_father(grandFather)
        self.save()

        return grandFather

    def add_grandMother(self, grandMother):
        pass

    def add_sonOfSon(self, son):
        pass

    def add_daughterOfSon(self, daughter):
        pass

    def add_paternalSister(self, sister):
        pass

    def add_paternalBrother(self, brother):
        pass

    def add_maternalSister(self, sister):
        pass

    def add_maternalBrother(self, brother):
        pass

    def add_sonOfBrother(self, sonOfBrother):
        pass

    def add_sonOfPaternalBrother(self, sonOfPaternalBrother):
        pass

    def add_uncle(self, uncle):
        pass

    def add_paternalUncle(self, uncle):
        pass

    def add_sonOfUncle(self, sonOfUncle):
        pass

    def add_sonOfPaternalUncle(self, sonOfPaternalUncle):
        pass

    def __str__(self):
        return f"{self.first_name} id: {self.id}"


class Marriage(models.Model):
    """Marriage Class"""
    male = models.ForeignKey(Person,null=True, on_delete=models.CASCADE,related_name='male_marriages',blank=True)
    female = models.ForeignKey(Person,null=True, on_delete=models.CASCADE,related_name='female_marriages',blank=True)

    def add_male(self, person):
        self.male = person
        self.save()

    def add_female(self, person):
        self.female = person
        self.save()

    def __str__(self):
        return "id: " + str(self.id) + " " +(self.male.first_name if self.male  else "") + " " + (self.female.first_name if self.female else "")


class Calculation(models.Model):
    """Calculation for bequest class"""
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE, related_name="layers")
    shares = models.IntegerField(default=0)      # LCM for all prescribed shares
    excess = models.BooleanField(default=False)       # if prescribed shares is greater than gcm
    shortage = models.BooleanField(default=False)
    residual_shares = models.IntegerField(default=0)
    correction = models.BooleanField(default=False)  # shares and heirs number division should give no fractions
    shortage_calc = models.BooleanField(default=False)
    shortage_calc_shares = models.IntegerField(default=0)
    shortage_union_shares = models.IntegerField(default=0)
    shares_excess = models.IntegerField(default=0)
    shares_corrected = models.IntegerField(default=0)
    shares_shorted = models.IntegerField(default=0)
    maternal_quote = models.BooleanField(default=False)
    common_quote = models.BooleanField(default=False) # siblings share quote with maternal siblings in case of no remainder
    user = models.ForeignKey(User,on_delete=models.CASCADE,null=True)
    name = models.CharField(max_length=200)

    def add_father(self, father):
        return father.add(calc=self)

    def add_mother(self, mother):
        return mother.add(calc=self)

    def add_husband(self, husband):
        return husband.add(calc=self)

    def add_wife(self, wife):
        return wife.add(calc=self)

    def add_daughter(self, daughter, mother, father):
        return daughter.add(calc=self, mother=mother, father=father)

    def add_son(self, son, mother, father):
        return son.add(calc=self, mother=mother, father=father)

    def add_brother(self, heir):
        heir.add(calc=self)
        heir.save()
        return heir

    def add_sister(self, heir):
        heir.add(calc=self)
        heir.save()
        return heir

    def add_grandFather(self, heir):
        heir.add(calc=self)
        heir.save()
        return heir

    def add_grandMother(self, heir):
        heir.add(calc=self)
        heir.save()
        return heir

    def add_sonOfSon(self, heir):
        heir.add(calc=self)
        heir.save()
        return heir

    def add_daughterOfSon(self, heir):
        heir.add(calc=self)
        heir.save()
        return heir

    def add_paternalSister(self, heir):
        heir.add(calc=self)
        heir.save()
        return heir

    def add_paternalBrother(self, heir):
        heir.add(calc=self)
        heir.save()
        return heir

    def add_maternalSister(self, heir):
        heir.add(calc=self)
        heir.save()
        return heir

    def add_maternalBrother(self, heir):
        heir.add(calc=self)
        heir.save()
        return heir

    def add_sonOfBrother(self, heir):
        heir.add(calc=self)
        heir.save()
        return heir

    def add_sonOfPaternalBrother(self, heir):
        heir.add(calc=self)
        heir.save()
        return heir

    def add_uncle(self, heir):
        heir.add(calc=self)
        heir.save()
        return heir

    def add_paternalUncle(self, heir):
        heir.add(calc=self)
        heir.save()
        return heir

    def add_sonOfUncle(self, heir):
        heir.add(calc=self)
        heir.save()
        return heir

    def add_sonOfPaternalUncle(self, heir):
        heir.add(calc=self)
        heir.save()
        return heir

    def __str__(self):
        return str(self.name)

    def get_absolute_url(self):
        return reverse('calc:detail', args=[self.id])


class Deceased(Person):
    """Deceased class"""
    heir = models.ForeignKey("Heir", null=True, blank=True, on_delete=NON_POLYMORPHIC_CASCADE, related_name="later_deaths")
    death_order = models.IntegerField(default=1)
    estate = models.IntegerField()
    calc = models.ForeignKey(Calculation, on_delete=NON_POLYMORPHIC_CASCADE,null=True)
    def get_absolute_url(self):
        return reverse('calc:detail', args=[self.calc.id])


class Heir(Person):
    """Heir class"""
    # Free the inherited Person.heir name for Deceased.heir.
    person_ptr = models.OneToOneField(Person, on_delete=models.CASCADE, parent_link=True, primary_key=True, related_name="heir_row")
    same_person = models.ForeignKey("self", null=True, blank=True, on_delete=NON_POLYMORPHIC_CASCADE, related_name="person_rows")
    quote = models.DecimalField(max_digits=11, decimal_places=10, default=0)  #prescribed share
    shared_quote = models.BooleanField(default=False)    #prescribed share is shared with other heir like 2 daughters
    share = models.IntegerField(default=0)
    corrected_share = models.IntegerField(default=0)
    shorted_share = models.IntegerField(default=0)
    amount = models.DecimalField(max_digits=20, decimal_places=2, default=0)
    asaba = models.BooleanField(default=False)           #agnate or residuary
    blocked = models.BooleanField(default=False)         # restricted from inheritance
    quote_reason = models.CharField(max_length=255, default="")
    correction = models.BooleanField(default=False)
    shortage_calc = models.BooleanField(default = False)
    shortage_calc_share = models.IntegerField(default=0)
    shortage_union_share = models.IntegerField(default=0)
    abstract = True
    calc = models.ForeignKey(Calculation, on_delete=NON_POLYMORPHIC_CASCADE,null=True)
    def get_absolute_url(self):
        return reverse('calc:detail', args=[self.calc.id])
    def __str__(self):
        return (self.first_name if self.first_name else " ")


class Father(Heir):
    """Father class"""
    def add(self, calc):
        calc.deceased_set.first().add_father(father=self)


class Mother(Heir):
    """Mother class"""
    def add(self, calc):
        calc.deceased_set.first().add_mother(mother=self)


class Husband(Heir):
    """Husbnad class"""
    def add(self, calc):
        calc.deceased_set.first().add_husband(husband=self)


class Wife(Heir):
    """Wife class"""
    def add(self, calc):
        calc.deceased_set.first().add_wife(wife=self)


class Daughter(Heir):
    """Daughter Class"""
    def add(self, calc, mother, father):
        calc.deceased_set.first().add_daughter(daughter=self, mother=mother, father=father)


class Son(Heir):
    """Son Class"""
    def add(self, calc, mother, father):
        calc.deceased_set.first().add_son(son=self, mother=mother, father=father)


class Brother(Heir):
    """Brother Class"""
    def add(self, calc):
        calc.deceased_set.first().add_brother(brother=self)


class Sister(Heir):
    """Sister Class"""
    def add(self, calc):
        calc.deceased_set.first().add_sister(sister=self)


class GrandFather(Heir):
    """GrandFather Class"""
    def add(self, calc):
        calc.deceased_set.first().add_grandFather(grandFather=self)


class GrandMother(Heir):
    """GrandMother class: the paternal grandmother, the father's mother."""
    def add(self, calc):
        calc.deceased_set.first().add_grandMother(grandMother=self)


class MaternalGrandMother(Heir):
    """MaternalGrandMother class: the mother's mother."""
    def add(self, calc):
        pass


class SonOfSon(Heir):
    """SonOfSon class"""
    def add(self, calc):
        calc.deceased_set.first().add_sonOfSon(son=self)


class DaughterOfSon(Heir):
    """DaughterOfSon Class"""
    def add(self, calc, ):
        calc.deceased_set.first().add_daughterOfSon(daughter=self)


class PaternalSister(Heir):
    """PaternalSister Class"""
    def add(self, calc):
        calc.deceased_set.first().add_paternalSister(sister=self)


class PaternalBrother(Heir):
    """PaternalBrother Class"""
    def add(self, calc):
        calc.deceased_set.first().add_paternalBrother(brother=self)


class MaternalSister(Heir):
    """MaternalSister Class"""
    def add(self, calc):
        calc.deceased_set.first().add_maternalSister(sister=self)


class MaternalBrother(Heir):
    """MaternalBrother Class"""
    def add(self, calc):
        calc.deceased_set.first().add_maternalBrother(brother=self)


class SonOfBrother(Heir):
    """Son of Brother class"""
    def add(self, calc):
        calc.deceased_set.first().add_sonOfBrother(sonOfBrother=self)


class SonOfPaternalBrother(Heir):
    """Son of Paternal Brother class"""
    def add(self, calc):
        calc.deceased_set.first().add_sonOfPaternalBrother(sonOfPaternalBrother=self)


class Uncle(Heir):
    """Uncle class"""
    def add(self, calc):
        calc.deceased_set.first().add_uncle(uncle=self)


class PaternalUncle(Heir):
    """Paternal Uncle class"""
    def add(self, calc):
        calc.deceased_set.first().add_paternalUncle(uncle=self)


class SonOfUncle(Heir):
    """Son of Uncle class"""
    def add(self, calc):
        calc.deceased_set.first().add_sonOfUncle(sonOfUncle=self)


class SonOfPaternalUncle(Heir):
    """Son of Paternal Uncle class"""
    def add(self, calc):
        calc.deceased_set.first().add_sonOfPaternalUncle(sonOfPaternalUncle=self)

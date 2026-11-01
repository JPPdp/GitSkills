---
updatedAt: 2025-09-23T21:12:43.000Z
---

Fetch the complete documentation index at: https://documentation.bamboohr.com/llms.txt. Use this file to discover all available pages before exploring further. Append .md to any documentation page URL to get its markdown version.

# Field Names

<Table align={["left","left","left"]}>
  <thead>
    <tr>
      <th style={{ textAlign: "left" }}>
        API Field Name
      </th>

      <th style={{ textAlign: "left" }}>
        Type
      </th>

      <th style={{ textAlign: "left" }}>
        Description
      </th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <td style={{ textAlign: "left" }}>
        acaStatus
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        Deprecated please use ‘acaStatusCategory’.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        acaStatusCategory
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's ACA (Affordable Care Act) status. This field can not be updated directly but is calculated based on mappings for employment statuses found on the employmentStatus table. Options are: "contractor", "full-time", "intern-eligible", "intern-ineligible", "part-time-eligible", "part-time-ineligible", "seasonal".
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        address1
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's first address line.\
        Contacts: the first address line of an employee's contact.\
        Dependents: the first address line of an employee's dependent.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        address2
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's second address line.\
        Contacts: the second address line of an employee's contact.\
        Dependents: the second address line of an employee's dependent.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        age
      </td>

      <td style={{ textAlign: "left" }}>
        integer
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's age. To change age, update dateOfBirth field.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        amount
      </td>

      <td style={{ textAlign: "left" }}>
        currency
      </td>

      <td style={{ textAlign: "left" }}>
        Bonus: the dollar amount of an employee's bonus.\
        Commission: the dollar amount of an employee's commission.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        bestEmail
      </td>

      <td style={{ textAlign: "left" }}>
        email
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's work email if set, otherwise their home email.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        birthday
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's month and day of birth. To change birthday, update dateOfBirth field.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        bonusAmount
      </td>

      <td style={{ textAlign: "left" }}>
        currency
      </td>

      <td style={{ textAlign: "left" }}>
        The amount of the most recent bonus.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        bonusComment
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        Comment about the most recent bonus.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        bonusDate
      </td>

      <td style={{ textAlign: "left" }}>
        date
      </td>

      <td style={{ textAlign: "left" }}>
        The date of the last bonus.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        bonusReason
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The reason for the most recent bonus.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        category
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        Employee Assets: The category of an employee's asset.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        certificationNumber
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The identification number of an employee's certification.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        city
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's city.\
        Contacts: the city of an employee's contact.\
        Dependents: the city of an employee's dependent.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        cliffMonths
      </td>

      <td style={{ textAlign: "left" }}>
        integer
      </td>

      <td style={{ textAlign: "left" }}>
        The number of months until an employee can receive any ownership of their equity grant.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        comment
      </td>

      <td style={{ textAlign: "left" }}>
        textarea
      </td>

      <td style={{ textAlign: "left" }}>
        Field for additional comments in the bonus, commission, compensation, and employmentStatus tables.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        comments
      </td>

      <td style={{ textAlign: "left" }}>
        textarea
      </td>

      <td style={{ textAlign: "left" }}>
        Field for additional comments in the employeeStockOptions table.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        commissionAmount
      </td>

      <td style={{ textAlign: "left" }}>
        currency
      </td>

      <td style={{ textAlign: "left" }}>
        The amount of the most recent commission.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        commissionComment
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        Comment about the most recent commission.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        commissionDate
      </td>

      <td style={{ textAlign: "left" }}>
        date
      </td>

      <td style={{ textAlign: "left" }}>
        The date of the last commission.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        commisionDate
      </td>

      <td style={{ textAlign: "left" }}>
        date
      </td>

      <td style={{ textAlign: "left" }}>
        This field name contains a typo, and exists for backwards compatibility.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        completionDate
      </td>

      <td style={{ textAlign: "left" }}>
        date
      </td>

      <td style={{ textAlign: "left" }}>
        Employee Certification: the date that the certification was completed.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        cost
      </td>

      <td style={{ textAlign: "left" }}>
        currency
      </td>

      <td style={{ textAlign: "left" }}>
        Employee Assets: the asset's cost.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        country
      </td>

      <td style={{ textAlign: "left" }}>
        country
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's country.\
        Contacts: the country of an employee's contact.\
        Dependents: the country of an employee's dependent.\
        Employee Visa: the issuing country of an employee's visa.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        createdByUserId
      </td>

      <td style={{ textAlign: "left" }}>
        integer
      </td>

      <td style={{ textAlign: "left" }}>
        The id of the user who created the employee. Read only. May be null if employee was created before the release of this field.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        customGrantTypeName
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        Custom name given to this equity grant.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        date
      </td>

      <td style={{ textAlign: "left" }}>
        date
      </td>

      <td style={{ textAlign: "left" }}>
        Bonus: The date that an employee earned a bonus.\
        Commission: The date that an employee earned a commission.\
        Earnings: The date of employee earnings.\
        Employee Visa: Sorting date.\
        Employment Status: the date that an employee gained a new status.\
        Job Info: the date of an employee's role.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        dateLoaned
      </td>

      <td style={{ textAlign: "left" }}>
        date
      </td>

      <td style={{ textAlign: "left" }}>
        The date that an asset was loaned to an employee.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        dateOfBirth
      </td>

      <td style={{ textAlign: "left" }}>
        date
      </td>

      <td style={{ textAlign: "left" }}>
        The date the employee was born.\
        Dependents: the date that the employee's dependent was born.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        dateReturned
      </td>

      <td style={{ textAlign: "left" }}>
        date
      </td>

      <td style={{ textAlign: "left" }}>
        The date that an asset was returned by an employee.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        degree
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The type of degree pursued and/or attained through an employee's education. ie: "Associate's", "Bachelor's", "Doctorate", "Master's", or custom.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        department
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's current (unless accessing Job History table) department.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        description
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        Employee Assets: the description of an employee's asset.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        displayName
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's name displayed in a format configured by the user. Read only.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        division
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's current (unless accessing Job History table) division.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        eeo
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's EEO job category. These are defined by the U.S. Equal Employment Opportunity Commission.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        ein
      </td>

      <td style={{ textAlign: "left" }}>
        ein
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's Employee Identification number.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        email
      </td>

      <td style={{ textAlign: "left" }}>
        email
      </td>

      <td style={{ textAlign: "left" }}>
        The email address of an employee's contact.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        employeeNumber
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        Employee number (assigned by your company).
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        employmentHistoryStatus
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's current employment status. Options are customized by account. Read-only starting with version 1.1; update using the employmentStatus table.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        employmentStatus
      </td>

      <td style={{ textAlign: "left" }}>
        list 
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's employment status. ie: "Contractor", "Full-Time", "Furloughed", "Part-Time", "Terminated", or custom.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        endDate
      </td>

      <td style={{ textAlign: "left" }}>
        date
      </td>

      <td style={{ textAlign: "left" }}>
        Employee Education: the date that an employee graduated, or otherwise stopped attending school.\
        Compensation: the date that an employee stopped earning a specific compensation rate.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        ethnicity
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's ethnicity.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        exempt
      </td>

      <td style={{ textAlign: "left" }}>
        exempt
      </td>

      <td style={{ textAlign: "left" }}>
        The FLSA Overtime Status (Exempt or Non-exempt).
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        expirationDate
      </td>

      <td style={{ textAlign: "left" }}>
        date
      </td>

      <td style={{ textAlign: "left" }}>
        Employee Certification: the expiration date of a certification.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        expires
      </td>

      <td style={{ textAlign: "left" }}>
        date
      </td>

      <td style={{ textAlign: "left" }}>
        Employee Visa: the expiration date of a visa.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        expiryDate
      </td>

      <td style={{ textAlign: "left" }}>
        passport\_expiry
      </td>

      <td style={{ textAlign: "left" }}>
        The expiration date of an employee's passport.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        firstName
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's first name.\
        Dependents: the first name of an employee's dependent.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        flsaCode
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        Deprecated please use 'exempt'.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        fullName1
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's first and last name. (e.g., John Doe). Read only.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        fullName2
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's last and first name. (e.g., Doe, John). Read only.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        fullName3
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's full name and their preferred name. (e.g., Doe, John Quentin (JDog)). Read only.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        fullName4
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's full name without their preferred name, last name first. (e.g., Doe, John Quentin). Read only.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        fullName5
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's full name without their preferred name, first name first. (e.g., John Quentin Doe). Read only.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        gender
      </td>

      <td style={{ textAlign: "left" }}>
        gender
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's gender. ie: "Male", "Female", or "Non-binary" (If expanded gender options are enabled).\
        Dependents: the gender of an employee's dependent.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        gpa
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The gpa attained by an employee at one educational institution.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        grantDate
      </td>

      <td style={{ textAlign: "left" }}>
        date
      </td>

      <td style={{ textAlign: "left" }}>
        The date that an employee was initially awarded the equity grant or stock options.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        grantTypeId
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The type of equity grant. ie: "ISO", "MIU", "NSO", "RSA", "RSU".
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        hireDate
      </td>

      <td style={{ textAlign: "left" }}>
        date
      </td>

      <td style={{ textAlign: "left" }}>
        The date the employee was hired.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        homeEmail
      </td>

      <td style={{ textAlign: "left" }}>
        email
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's home email address.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        homePhone
      </td>

      <td style={{ textAlign: "left" }}>
        phone
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's home phone number.\
        Contact: the home phone number of an employee's contact.\
        Dependents: the home phone number of an employee's dependent.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        id
      </td>

      <td style={{ textAlign: "left" }}>
        integer
      </td>

      <td style={{ textAlign: "left" }}>
        The employee ID automatically assigned by BambooHR. Read only.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        includeInPayroll
      </td>

      <td style={{ textAlign: "left" }}>
        bool
      </td>

      <td style={{ textAlign: "left" }}>
        Should employee be included in payroll (Yes or No).
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        isPhotoUploaded
      </td>

      <td style={{ textAlign: "left" }}>
        bool
      </td>

      <td style={{ textAlign: "left" }}>
        Whether a photo has been uploaded for the employee. Read only.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        issued
      </td>

      <td style={{ textAlign: "left" }}>
        date
      </td>

      <td style={{ textAlign: "left" }}>
        Employee Visa: The issue date of a visa.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        issuedDate
      </td>

      <td style={{ textAlign: "left" }}>
        passport\_issued
      </td>

      <td style={{ textAlign: "left" }}>
        The date that an employee's passport expired
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        issuingCountry
      </td>

      <td style={{ textAlign: "left" }}>
        country
      </td>

      <td style={{ textAlign: "left" }}>
        The country that issued an employee's passport.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        jobTitle
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The current (unless accessing Job History table) value of the employee's job title, updating this field will create a new row in position history.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        lastChanged
      </td>

      <td style={{ textAlign: "left" }}>
        timestamp
      </td>

      <td style={{ textAlign: "left" }}>
        The date and time that the employee record was last changed.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        lastName
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's last name.\
        Dependents: the last name of an employee's dependent.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        location
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's current (unless accessing Job History table) location.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        major
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The major or specialization that an employee attained through education.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        maritalStatus
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's marital status. ie: "Single", "Married", or "Domestic Partnership".
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        middleName
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's middle name.\
        Dependents: the middle name of an employee's dependent.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        mobilePhone
      </td>

      <td style={{ textAlign: "left" }}>
        phone
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's mobile phone number.\
        Contacts: the mobile phone number of an employee's contact.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        name
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The name of an employee's contact.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        nationalId
      </td>

      <td style={{ textAlign: "left" }}>
        national\_id
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's National ID number.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        nationality
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's nationality.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        nin
      </td>

      <td style={{ textAlign: "left" }}>
        nin
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's NIN number.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        note
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        Field for additional notes in the employeeVisas table
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        notes
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        Field for additional notes in the employeeAssets table.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        notes
      </td>

      <td style={{ textAlign: "left" }}>
        textarea
      </td>

      <td style={{ textAlign: "left" }}>
        Field for additional notes in the employeeCertifications table.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        numberOfEquityGranted
      </td>

      <td style={{ textAlign: "left" }}>
        integer
      </td>

      <td style={{ textAlign: "left" }}>
        The number of ownership-units given to an employee through an equity grant.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        numberOptionsGranted
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The number of stock options provided to an employee.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        optionPrice
      </td>

      <td style={{ textAlign: "left" }}>
        currency
      </td>

      <td style={{ textAlign: "left" }}>
        The cost to buy or sell stock options.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        originalHireDate
      </td>

      <td style={{ textAlign: "left" }}>
        date
      </td>

      <td style={{ textAlign: "left" }}>
        The date the employee was originally hired. Available starting with version 1.1.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        overtimeRate
      </td>

      <td style={{ textAlign: "left" }}>
        currency
      </td>

      <td style={{ textAlign: "left" }}>
        An employee's pay rate for overtime work. Note that the 'exempt' field must be set to "Non-exempt" for this to update.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        paidPer
      </td>

      <td style={{ textAlign: "left" }}>
        paid\_per
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's current (unless accessing Compensation History table) pay per. ie: "Hour", "Day", "Week", "Month", "Quarter", "Year".
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        passportNumber
      </td>

      <td style={{ textAlign: "left" }}>
        passport\_number
      </td>

      <td style={{ textAlign: "left" }}>
        The passport number.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        payChangeReason
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The reason for the employee's last pay rate change.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        payGroup
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The custom pay group that the employee belongs to.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        payGroupId
      </td>

      <td style={{ textAlign: "left" }}>
        integer
      </td>

      <td style={{ textAlign: "left" }}>
        The ID value corresponding to the pay group that an employee belongs to.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        payRate
      </td>

      <td style={{ textAlign: "left" }}>
        currency
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's current pay rate (e.g., $8.25).
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        payRateEffectiveDate
      </td>

      <td style={{ textAlign: "left" }}>
        date
      </td>

      <td style={{ textAlign: "left" }}>
        The day the most recent change was made.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        payType
      </td>

      <td style={{ textAlign: "left" }}>
        pay\_type
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's current pay type. ie: "hourly", "salary", "commission", "exception hourly", "monthly", "weekly", "piece rate", "contract", "daily", "pro rata".
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        payFrequency
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's current pay frequency. ie: "Weekly", "Every other week", "Twice a month", "Monthly", "Quarterly", "Twice a year", or "Yearly"
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        paySchedule
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's current (unless accessing Compensation History table) pay schedule.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        payScheduleId
      </td>

      <td style={{ textAlign: "left" }}>
        integer
      </td>

      <td style={{ textAlign: "left" }}>
        The ID value corresponding to the pay schedule that an employee belongs to.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        plan
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The benefit plan that gives the employee the right to purchase stock options.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        preferredName
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's preferred name.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        primaryContact
      </td>

      <td style={{ textAlign: "left" }}>
        checkbox
      </td>

      <td style={{ textAlign: "left" }}>
        Is this contact the employee's primary contact?
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        priorYear
      </td>

      <td style={{ textAlign: "left" }}>
        currency
      </td>

      <td style={{ textAlign: "left" }}>
        The amount earned by an employee. This field is relevant for W2 and K1 tax forms.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        rate
      </td>

      <td style={{ textAlign: "left" }}>
        currency
      </td>

      <td style={{ textAlign: "left" }}>
        The amount of money an employee is earning per hour or salary.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        reason
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        Bonus: the reason for an employee's bonus.\
        Compensation: the reason for a change in an employee's compensation.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        relationship
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The relationship of an employee with their contact. ie: "Brother", "Daughter", "Father", "Friend", "Husband", "Mother", "Sister", "Son", "Wife", or custom. 
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        relationship
      </td>

      <td style={{ textAlign: "left" }}>
        relationship
      </td>

      <td style={{ textAlign: "left" }}>
        The relationship of an employee with their dependent. ie: "Spouse", "Domestic partner", "Child", "Foster child", "Step child".
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        reportsTo
      </td>

      <td style={{ textAlign: "left" }}>
        employee
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's manager.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        school
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The school that an employee attended.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        serialNumber
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        Employee Assets: the serial number of an employee's asset.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        sin
      </td>

      <td style={{ textAlign: "left" }}>
        sin
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's Canadian Social Insurance Number.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        ssn
      </td>

      <td style={{ textAlign: "left" }}>
        ssn
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's Social Security number.\
        Dependents: the Social Security number of an employee's dependent.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        standardHoursPerWeek
      </td>

      <td style={{ textAlign: "left" }}>
        integer
      </td>

      <td style={{ textAlign: "left" }}>
        The number of hours the employee works in a standard week.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        startDate
      </td>

      <td style={{ textAlign: "left" }}>
        date
      </td>

      <td style={{ textAlign: "left" }}>
        Employee Education: the date that an employee started at a school.\
        Compensation: the date that an employee started earning a certain compensation rate.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        state
      </td>

      <td style={{ textAlign: "left" }}>
        state
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's state/province.\
        Contacts: the state/province of an employee's contact.\
        Dependents: the state/province of an employee's dependent.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        stateCode
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The 2 character abbreviation for the employee's state (US only). Read only.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        status
      </td>

      <td style={{ textAlign: "left" }}>
        status
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's employee status\
        Options are: "Active", "Inactive".
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        strikePrice
      </td>

      <td style={{ textAlign: "left" }}>
        currency
      </td>

      <td style={{ textAlign: "left" }}>
        The cost per ownership-unit of an equity grant.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        supervisor
      </td>

      <td style={{ textAlign: "left" }}>
        employee
      </td>

      <td style={{ textAlign: "left" }}>
        The employee’s current supervisor. Read only.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        supervisorEId
      </td>

      <td style={{ textAlign: "left" }}>
        integer
      </td>

      <td style={{ textAlign: "left" }}>
        The ID of the employee's current supervisor. Read only.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        supervisorEmail
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The email of the employee's current supervisor. Read only.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        supervisorId
      </td>

      <td style={{ textAlign: "left" }}>
        integer
      </td>

      <td style={{ textAlign: "left" }}>
        The 'employeeNumber' of the employee's current supervisor. Read only.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        terminationDate
      </td>

      <td style={{ textAlign: "left" }}>
        date
      </td>

      <td style={{ textAlign: "left" }}>
        The date the employee was terminated. Read-only starting with version 1.1; update using the employmentStatus table.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        terminationRegrettable
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        Whether or not an employee's termination was regrettable by the company. This is only relevant if an employee's employment status is being updated to "Terminated" and the terminationType is "Resignation".\
        Options are: "Regrettable" or "Non-Regrettable".
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        terminationRehireId
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's eligibility for rehire. This is only relevant if an employee's employment status is being updated to "Terminated".\
        Options are: "Yes", "No", "Upon review". 
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        terminationStatusId
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The reason for the employee's termination. ie: "Attendance", "End of Season", "Other employment", "Performance", "Relocation". This is only relevant if an employee's employment status is being updated to 'Terminated'.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        terminationTypeId
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The type of an employee's termination. This is only relevant if an employee's employment status is being updated to 'Terminated'.\
        Options are: "Death", "Resignation (Voluntary)", "Termination (Involuntary)". 
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        timeTrackingEnabled
      </td>

      <td style={{ textAlign: "left" }}>
        bool
      </td>

      <td style={{ textAlign: "left" }}>
        Should time tracking be enabled for the employee (Yes or No).
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        title
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        Employee Certifications: The name of the certification.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        type
      </td>

      <td style={{ textAlign: "left" }}>
        pay\_type
      </td>

      <td style={{ textAlign: "left" }}>
        The the unit of pay for an employee.\
        Options are: "Hourly", "Salary", or "Commission Only".
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        vestingDate
      </td>

      <td style={{ textAlign: "left" }}>
        date
      </td>

      <td style={{ textAlign: "left" }}>
        The date that an employee gains full ownership of stock options.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        vestingGrantDate
      </td>

      <td style={{ textAlign: "left" }}>
        date
      </td>

      <td style={{ textAlign: "left" }}>
        The date that an employee gains full ownership of an equity grant.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        vestingMonths
      </td>

      <td style={{ textAlign: "left" }}>
        integer
      </td>

      <td style={{ textAlign: "left" }}>
        The number of months until the employee has full ownership of an equity grant.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        vestingScheduleId
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The frequency of transferring an equity grant to an employee.\
        Options are: "Annually", "Monthly", or "Quarterly".
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        visaType
      </td>

      <td style={{ textAlign: "left" }}>
        list
      </td>

      <td style={{ textAlign: "left" }}>
        The type of an employee's visa. ie: "B1", "B2", "H1B", "H2B", "L1A", "L1B", "Permanent Resident", "TN1".
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        workEmail
      </td>

      <td style={{ textAlign: "left" }}>
        email
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's work email address.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        workPhone
      </td>

      <td style={{ textAlign: "left" }}>
        phone
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's work phone number, without extension.\
        Contacts: the work phone number of an employee's contact, without extension.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        workPhoneExtension
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's work phone extension (if any).\
        Contacts: the work phone extension of an employee's contact.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        workPhonePlusExtension
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's work phone and extension. Read only.
      </td>
    </tr>

    <tr>
      <td style={{ textAlign: "left" }}>
        zipcode
      </td>

      <td style={{ textAlign: "left" }}>
        text
      </td>

      <td style={{ textAlign: "left" }}>
        The employee's ZIP code.\
        Contacts: the ZIP code of an employee's contact.\
        Dependents: the ZIP code of an employee's dependent.
      </td>
    </tr>
  </tbody>
</Table>